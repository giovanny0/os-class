#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <unistd.h>

#include "encryptor.h"

// Globals
int* shared_array = NULL;
atomic_int shared_key = -1;
unsigned int target_hash = 0;
pthread_mutex_t array_mutex = PTHREAD_MUTEX_INITIALIZER;

typedef struct {
  int start;
  int end;
  int cpu_dec;
} DecryptorArgs;

void* decryptor_thread(void* arg) {
  DecryptorArgs* args = (DecryptorArgs*)arg;

  // Pin to CPU_DEC
  cpu_set_t cpuset;
  CPU_ZERO(&cpuset);
  CPU_SET(args->cpu_dec, &cpuset);
  pthread_setaffinity_np(pthread_self(), sizeof(cpu_set_t), &cpuset);

  // Lower priority
  setpriority(PRIO_PROCESS, syscall(SYS_gettid), 15);

  // Wait for encryptor to finish populating the array
  pthread_mutex_lock(&array_mutex);
  pthread_mutex_unlock(&array_mutex);

  // Sum the shared array
  int sum = 0;
  for (int i = 0; i < ARRAY_SIZE; i++) {
    sum += shared_array[i];
  }

  // Search assigned key range
  for (int key = args->start; key < args->end; key++) {
    if (atomic_load(&shared_key) != -1) break;
    unsigned int candidate = (unsigned int)((sum ^ key) * 104729);
    if (candidate == target_hash) {
      atomic_store(&shared_key, key);
      break;
    }
  }

  return NULL;
}

int main(int argc, char* argv[]) {
  if (argc != 5) {
    printf("Usage: %s <N_THREADS> <CHECK_TIME_MS> <CPU_ENC> <CPU_DEC>\n",
           argv[0]);
    return 1;
  }

  int n_threads = atoi(argv[1]);
  int check_time_ms = atoi(argv[2]);
  int cpu_enc = atoi(argv[3]);
  int cpu_dec = atoi(argv[4]);

  // Allocate shared array at fixed address using mmap
  shared_array = (int*)mmap(FIXED_ADDR,
                             ARRAY_SIZE * sizeof(int),
                             PROT_READ | PROT_WRITE,
                             MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED,
                             -1, 0);
  if (shared_array == MAP_FAILED) {
    perror("mmap");
    return 1;
  }

  // Launch encryptor thread pinned to CPU_ENC
  pthread_t enc_thread;
  EncryptorArgs enc_args = {check_time_ms, cpu_enc};
  pthread_create(&enc_thread, NULL, encryptor_thread, &enc_args);

  // Sleep briefly to ensure encryptor initializes
  usleep(10000);

  // Launch decryptor threads, dividing key space evenly
  pthread_t* dec_threads = malloc(n_threads * sizeof(pthread_t));
  DecryptorArgs* dec_args = malloc(n_threads * sizeof(DecryptorArgs));

  int range = MAX_KEY / n_threads;
  for (int i = 0; i < n_threads; i++) {
    dec_args[i].start = i * range;
    dec_args[i].end = (i == n_threads - 1) ? MAX_KEY : (i + 1) * range;
    dec_args[i].cpu_dec = cpu_dec;
    pthread_create(&dec_threads[i], NULL, decryptor_thread, &dec_args[i]);
  }

  // Wait for all threads
  pthread_join(enc_thread, NULL);
  for (int i = 0; i < n_threads; i++) {
    pthread_join(dec_threads[i], NULL);
  }

  free(dec_threads);
  free(dec_args);

  // Unmap memory block
  munmap(shared_array, ARRAY_SIZE * sizeof(int));

  return 0;
}
