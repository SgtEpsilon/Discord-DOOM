/*
 * doomgeneric_shm.c
 *
 * Drop-in replacement for doomgeneric_sdl.c (or your platform implementation).
 * Instead of rendering to a window, it writes each frame to a shared memory
 * file at $DOOM_SHM_PATH (default: /tmp/doom_shm).
 *
 * Frame format in the file:
 *   Bytes 0-3:   uint32_t frame counter (little-endian), incremented each frame
 *   Bytes 4-end: DOOM_WIDTH * DOOM_HEIGHT * 4 bytes of RGBA pixel data
 *
 * BUILD:
 *   1. Clone doomgeneric:
 *        git clone https://github.com/ozkl/doomgeneric.git
 *   2. Copy this file into the doomgeneric/ directory.
 *   3. Edit the Makefile to replace the platform .o with doomgeneric_shm.o:
 *        # Replace: OBJS += doomgeneric_sdl.o  (or whatever platform you use)
 *        # With:    OBJS += doomgeneric_shm.o
 *   4. Build:
 *        make
 *
 * KEYBOARD INPUT:
 *   The bot sends single-byte key codes to stdin, one per line.
 *   This file reads them in a background thread and injects them as DOOM events.
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <fcntl.h>
#include <unistd.h>
#include <pthread.h>
#include <errno.h>

#include "doomgeneric.h"
#include "doomkeys.h"

// ── SHM config ───────────────────────────────────────────────────────────────
#define DEFAULT_SHM_PATH "/tmp/doom_shm"
#define SHM_HEADER_SIZE  4   // uint32_t frame counter

static int    shm_fd = -1;
static char  *shm_buf = NULL;
static size_t shm_size = 0;
static uint32_t frame_counter = 0;

// ── Key input ─────────────────────────────────────────────────────────────────
#define KEY_QUEUE_SIZE 64
static unsigned char key_queue[KEY_QUEUE_SIZE];
static int key_queue_head = 0;
static int key_queue_tail = 0;
static pthread_mutex_t key_mutex = PTHREAD_MUTEX_INITIALIZER;

static void enqueue_key(unsigned char k) {
    pthread_mutex_lock(&key_mutex);
    int next = (key_queue_tail + 1) % KEY_QUEUE_SIZE;
    if (next != key_queue_head) {
        key_queue[key_queue_tail] = k;
        key_queue_tail = next;
    }
    pthread_mutex_unlock(&key_mutex);
}

static int dequeue_key(unsigned char *out) {
    pthread_mutex_lock(&key_mutex);
    if (key_queue_head == key_queue_tail) {
        pthread_mutex_unlock(&key_mutex);
        return 0;
    }
    *out = key_queue[key_queue_head];
    key_queue_head = (key_queue_head + 1) % KEY_QUEUE_SIZE;
    pthread_mutex_unlock(&key_mutex);
    return 1;
}

// stdin reader thread
static void *stdin_reader(void *arg) {
    (void)arg;
    char line[16];
    while (fgets(line, sizeof(line), stdin)) {
        if (line[0] != '\0' && line[0] != '\n') {
            enqueue_key((unsigned char)line[0]);
        }
    }
    return NULL;
}

// Map single-byte codes (sent by bot) to DOOM key constants
static unsigned char map_bot_key(unsigned char c) {
    switch (c) {
        case 0x01: return KEY_UPARROW;
        case 0x02: return KEY_LEFTARROW;
        case 0x03: return KEY_RIGHTARROW;
        case 0x04: return KEY_DOWNARROW;
        case ' ':  return KEY_FIRE;
        case 'e':  return KEY_USE;
        case ',':  return KEY_STRAFE_L;
        case '.':  return KEY_STRAFE_R;
        case '\r': return KEY_ENTER;
        case 0x1b: return KEY_ESCAPE;
        default:   return c;
    }
}

// ── doomgeneric API ───────────────────────────────────────────────────────────

void DG_Init() {
    const char *path = getenv("DOOM_SHM_PATH");
    if (!path) path = DEFAULT_SHM_PATH;

    shm_size = SHM_HEADER_SIZE + (size_t)DOOMGENERIC_RESX * DOOMGENERIC_RESY * 4;

    // Allocate shared memory buffer (simple file, readable by Python)
    shm_buf = (char *)calloc(1, shm_size);
    if (!shm_buf) {
        perror("calloc");
        exit(1);
    }

    shm_fd = open(path, O_CREAT | O_RDWR | O_TRUNC, 0644);
    if (shm_fd < 0) {
        perror("open shm");
        exit(1);
    }

    // Pre-fill with zeros
    if (write(shm_fd, shm_buf, shm_size) < 0) {
        perror("write shm init");
        exit(1);
    }

    fprintf(stderr, "[doomgeneric_shm] Initialized. SHM=%s res=%dx%d\n",
            path, DOOMGENERIC_RESX, DOOMGENERIC_RESY);

    // Start stdin reader thread
    pthread_t tid;
    pthread_create(&tid, NULL, stdin_reader, NULL);
    pthread_detach(tid);
}

void DG_DrawFrame() {
    if (!shm_buf || shm_fd < 0) return;

    // Convert DOOM's pixel buffer (BGRA/ARGB depending on platform) to RGBA
    // doomgeneric stores pixels as uint32_t in ARGB format (0xAARRGGBB)
    uint32_t *src = (uint32_t *)DG_ScreenBuffer;
    uint8_t  *dst = (uint8_t *)(shm_buf + SHM_HEADER_SIZE);
    int n = DOOMGENERIC_RESX * DOOMGENERIC_RESY;

    for (int i = 0; i < n; i++) {
        uint32_t px = src[i];
        dst[i * 4 + 0] = (px >> 16) & 0xFF; // R
        dst[i * 4 + 1] = (px >>  8) & 0xFF; // G
        dst[i * 4 + 2] = (px >>  0) & 0xFF; // B
        dst[i * 4 + 3] = 0xFF;               // A
    }

    // Update frame counter
    frame_counter++;
    memcpy(shm_buf, &frame_counter, 4);

    // Write entire buffer to file (Python reads it)
    lseek(shm_fd, 0, SEEK_SET);
    if (write(shm_fd, shm_buf, shm_size) < 0) {
        perror("write shm frame");
    }
}

void DG_SleepMs(uint32_t ms) {
    usleep(ms * 1000);
}

uint32_t DG_GetTicksMs() {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint32_t)(ts.tv_sec * 1000 + ts.tv_nsec / 1000000);
}

int DG_GetKey(int *pressed, unsigned char *doomKey) {
    unsigned char c;
    if (!dequeue_key(&c)) return 0;

    *pressed = 1;
    *doomKey = map_bot_key(c);

    // Also synthesize a key-release 50ms later (DOOM needs both press+release)
    // Simple approach: enqueue a synthetic release via the same path
    // (For now we just send press; held keys work because the bot re-sends them)
    return 1;
}

void DG_SetWindowTitle(const char *title) {
    (void)title; // headless — no window
}
