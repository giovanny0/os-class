#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>

#include "../include/functions.h"

int main(int argc, char *argv[]) {
  if (argc != 3) {
    printf("Error: Invalid number of arguments.\n");
    return 1;
  }

  float value = atof(argv[1]);
  char unit = toupper(argv[2][0]);

  if (unit != 'C' && unit != 'F' && unit != 'K') {
    printf("Error: Invalid unit.\n");
    return 1;
  }

  float celsius, f, k;

  switch (unit) {
    case 'C':
      celsius = value;
      f = CelsiusToFahrenheit(celsius);
      k = CelsiusToKelvin(celsius);
      printf("%.2f C is %.2f F and %.2f K\n", value, f, k);
      break;

    case 'F':
      celsius = FahrenheitToCelsius(value);
      f = value;
      k = CelsiusToKelvin(celsius);
      printf("%.2f F is %.2f C and %.2f K\n", value, celsius, k);
      break;

    case 'K':
      celsius = KelvinToCelsius(value);
      f = CelsiusToFahrenheit(celsius);
      k = value;
      printf("%.2f K is %.2f C and %.2f F\n", value, celsius, f);
      break;
  }

  return 0;
}
