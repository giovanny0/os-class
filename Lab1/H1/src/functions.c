#include <stdlib.h>
#include <string.h>

#include "functions.h"

Student *CreateCourse(int n) {
  if (n <= 0) {
    return NULL;
  }

  return (Student *)malloc((size_t)n * sizeof(Student));
}

void AddStudent(Student *s, char *name, float g1, float g2, float g3) {
  if (s == NULL) {
    return;
  }

  if (name == NULL) {
    s->name[0] = '\0';
  } else {
    strncpy(s->name, name, sizeof(s->name) - 1);
    s->name[sizeof(s->name) - 1] = '\0';
  }

  s->grades[0] = g1;
  s->grades[1] = g2;
  s->grades[2] = g3;
}

int FindTopStudent(Student *student_list, int count) {
  if (student_list == NULL || count <= 0) {
    return -1;
  }

  int top_index = 0;
  float top_avg = (student_list[0].grades[0] + student_list[0].grades[1] +
                   student_list[0].grades[2]) /
                  3.0f;

  for (int i = 1; i < count; ++i) {
    float avg = (student_list[i].grades[0] + student_list[i].grades[1] +
                 student_list[i].grades[2]) /
                3.0f;
    if (avg > top_avg) {
      top_avg = avg;
      top_index = i;
    }
  }

  return top_index;
}
