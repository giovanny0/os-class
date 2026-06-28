#define _GNU_SOURCE
#include "encryptor.h"

#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

void* encryptor_thread(void* arg) {
  EncryptorArgs* args = (EncryptorArgs*)arg;

  // 1. set CPU scheduling behavior

  // Nice Value
  setpriority(PRIO_PROCESS, syscall(SYS_gettid), 5);

  // CPU Affinity
  cpu_set_t cpuset;
  CPU_ZERO(&cpuset);
  CPU_SET(args->cpu_core, &cpuset);
  pthread_setaffinity_np(pthread_self(), sizeof(cpu_set_t), &cpuset);

  // 2. Verify mmap memory block
  if (shared_array != (int*)FIXED_ADDR) {
    printf("[ENCRYPTOR FAIL] Memory block not at FIXED_ADDR 0x500000000000!\n");
    fflush(stdout);
    exit(1);
  }

  printf("[ENCRYPTOR] Memory block successfully verified.\n");
  fflush(stdout);

  // 3. Populate array and calculate target hash
  srand(time(NULL));

  pthread_mutex_lock(&array_mutex);

  printf("[ENCRYPTOR] Mutex locked. Waiting 1 second to populate array.\n");
  fflush(stdout);
  sleep(1);  // ms to microseconds

  int sum = 0;
  for (int i = 0; i < ARRAY_SIZE; i++) {
    shared_array[i] = rand() % 100;
    sum += shared_array[i];
  }

  printf("[ENCRYPTOR] Memory block populated.\n");
  fflush(stdout);

  int secret_key = rand() % MAX_KEY;
  target_hash = (sum ^ secret_key) * 104729;

  printf(
      "[ENCRYPTOR] Target Hash generated. Waiting for decryption threads...\n");
  fflush(stdout);

  pthread_mutex_unlock(&array_mutex);

  // 4. Check for solution every X ms
  while (1) {
    if (shared_key == secret_key) {
      printf("[ENCRYPTOR] Decryption successful! Key found: %d\n", shared_key);
      fflush(stdout);
      break;
    }

    usleep(args->check_time_ms);  // ms to microseconds
  }
  return NULL;
}