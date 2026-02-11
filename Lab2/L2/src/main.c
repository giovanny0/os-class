#include <stdio.h>
#include <stdlib.h>

#include "../include/functions.h"

int main(int argc, char* argv[]) {
  if (argc < 2) {
    return 1;
  }

  int n = atoi(argv[1]);
  if (n <= 0) {
    return 1;
  }

  Item* inventory = CreateInventory(n);
  if (inventory == NULL) {
    return 1;
  }

  for (int i = 0; i < n; i++) {
    char name[50];
    float price;
    int quantity;

    // Single scanf per item
    if (scanf("%49s %f %d", name, &price, &quantity) != 3) {
      free(inventory);
      return 1;
    }

    AddItem(inventory, i, name, price, quantity);
  }

  float total = CalculateTotalValue(inventory, n);

  printf("Total Inventory Value: %.2f\n", total);

  free(inventory);
  return 0;
}
