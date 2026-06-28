#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#include "../include/functions.h"

static volatile sig_atomic_t tasks_completed = 0;
static int total_tasks = 0;

static void Sigusr1Handler(int sig, siginfo_t *info, void *ctx) {
  (void)sig;
  (void)ctx;
  int task_id = info->si_value.sival_int;

  struct timespec ts;
  clock_gettime(CLOCK_MONOTONIC, &ts);
  double timestamp = ts.tv_sec + ts.tv_nsec / 1e9;

  printf("[%.3fs] EXECUTING: %s (ID Dict: %d)\n", timestamp,
         TASK_DICTIONARY[task_id], task_id);
  fflush(stdout);

  tasks_completed++;
}

int main(int argc, char *argv[]) {
  if (argc < 3 || (argc % 2) == 0) {
    fprintf(stderr,
            "Usage: %s <task_id> <time_s> [<task_id> <time_s> ...]\n",
            argv[0]);
    return 1;
  }

  total_tasks = (argc - 1) / 2;

  struct sigaction sa;
  memset(&sa, 0, sizeof(sa));
  sa.sa_flags = SA_SIGINFO;
  sa.sa_sigaction = Sigusr1Handler;
  sigemptyset(&sa.sa_mask);
  sigaction(SIGUSR1, &sa, NULL);

  for (int i = 0; i < total_tasks; i++) {
    int task_id = atoi(argv[1 + i * 2]);
    double delay = atof(argv[2 + i * 2]);

    if (task_id < 0 || task_id >= MAX_TAREAS_DICCIONARIO) {
      fprintf(stderr, "Invalid task ID: %d\n", task_id);
      return 1;
    }

    struct sigevent sev;
    memset(&sev, 0, sizeof(sev));
    sev.sigev_notify = SIGEV_SIGNAL;
    sev.sigev_signo = SIGUSR1;
    sev.sigev_value.sival_int = task_id;

    timer_t timerid;
    timer_create(CLOCK_REALTIME, &sev, &timerid);

    struct itimerspec its;
    its.it_value.tv_sec = (time_t)delay;
    its.it_value.tv_nsec = (int64_t)((delay - its.it_value.tv_sec) * 1e9);
    its.it_interval.tv_sec = 0;
    its.it_interval.tv_nsec = 0;
    timer_settime(timerid, 0, &its, NULL);
  }

  while (tasks_completed < total_tasks) {
    pause();
  }

  printf("[System] Scheduling completed.\n");
  return 0;
}
