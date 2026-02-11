#include "../include/functions.h"

#include <math.h>

int Calculate(float n1, float n2, char op, float* result) {
  if (result == 0) {
    return -1;
  }

  switch (op) {
    case '+':
      *result = n1 + n2;
      return 0;

    case '-':
      *result = n1 - n2;
      return 0;

    case 'x':  // required by lab
    case '*':  // optional (nice to support)
      *result = n1 * n2;
      return 0;

    case '/':
      if (n2 == 0.0f) {
        return -1;
      }
      *result = n1 / n2;
      return 0;

    case '^':
      *result = powf(n1, n2);  // uses math library
      return 0;

    default:
      return -1;
  }
}
