#include "../include/functions.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

Item* CreateInventory(int size) {
  if (size <= 0) {
    return NULL;
  }

  Item* inv = (Item*)malloc(sizeof(Item) * size);
  return inv;
}

void AddItem(Item* inv, int index, char* name, float price, int quantity) {
  if (inv == NULL || index < 0) {
    return;
  }

  strncpy(inv[index].name, name, 49);
  inv[index].name[49] = '\0';  // ensure null termination

  inv[index].price = price;
  inv[index].quantity = quantity;
}

float CalculateTotalValue(Item* inv, int size) {
  if (inv == NULL || size <= 0) {
    return 0.0f;
  }

  float total = 0.0f;

  for (int i = 0; i < size; i++) {
    total += inv[i].price * inv[i].quantity;
  }

  return total;
}
