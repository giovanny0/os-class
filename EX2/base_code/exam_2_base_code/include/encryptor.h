#ifndef ENCRYPTOR_H
#define ENCRYPTOR_H

#include <pthread.h>
#include <stdatomic.h>

#define FIXED_ADDR (void*)0x500000000000
#define ARRAY_SIZE 1024
#define MAX_KEY 1000000

// Global variables to be defined in main.c
extern int* shared_array;
extern atomic_int shared_key;
extern pthread_mutex_t array_mutex;
extern unsigned int target_hash;

// Thread function and parameters
void* encryptor_thread(void* arg);

typedef struct {
  int check_time_ms;
  int cpu_core;
} EncryptorArgs;

#endif