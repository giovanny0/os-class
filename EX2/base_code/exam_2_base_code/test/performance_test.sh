#!/bin/bash

SCORE=0
TOTAL=60
OUT_FILE="exam_output.log"
BIN="../build/exam2"

echo "=== OS Exam 2 Automated Grader ==="

# Clean and Compile
rm -f $BIN $OUT_FILE
gcc ../src/main.c ../src/encryptor.c -I ../include/ -o $BIN -lpthread

if [ ! -f "$BIN" ]; then
    echo "FAIL: Could not compile code."
    exit 1
fi

# Parameters: 4 Threads, 1000ms interval, Encrypt on Core 1, Decrypt on Core 2
N_THREADS=5
CHECK_MS=1000
CPU_ENC=1
CPU_DEC=2

echo "Running Student Code in background..."
$BIN $N_THREADS $CHECK_MS $CPU_ENC $CPU_DEC > $OUT_FILE &
PID=$!

# Let the threads initialize
sleep 0.2

# Gather thread snapshot (TID, Core assigned, Nice value)
# Linux specifically outputs the threading info under the PID
THREAD_DATA=$(ps -T -p $PID -o tid,psr,ni --no-headers)

echo -e "\n--- Thread Snapshot ---"
echo -e "   TID  CPU  NI"
echo "$THREAD_DATA"


echo -e "\n--- Evaluating Results ---"

# TEST 1: MMAP Success (10 pts)
TEST1_PASSED=false
if grep -q "Memory block successfully verified" $OUT_FILE; then
    echo "[PASS] 1. MMAP Setup (Fixed Addr, Size, Type) (+10)"
    SCORE=$((SCORE + 10))
    TEST1_PASSED=true
else
    echo "[FAIL] 1. MMAP Setup failed or incorrect address."
fi


# TEST 2: Encryption Scheduling (10 pts)
if [ "$TEST1_PASSED" = true ]; then
# Check if at least one thread in our snapshot was on CPU_ENC with NI=5
COUNT_ENC=$(echo "$THREAD_DATA" | awk -v cpu="$CPU_ENC" -v nice="5" '$2==cpu && $3==nice {count++} END {print count+0}')
if [ "$COUNT_ENC" -gt 0 ]; then
    echo "[PASS] 2. Encryptor Thread on CPU $CPU_ENC with Nice=5 (+10)"
    SCORE=$((SCORE + 10))
    TEST2_PASSED=true
else
    echo "[FAIL] 2. Encryptor Scheduling incorrect."
    TEST2_PASSED=false
fi
else
    echo "[SKIP] 2. Encryptor Scheduling (previous test failed)"
    TEST2_PASSED=false
fi

# TEST 3: Decryption Scheduling (10 pts)
if [ "$TEST2_PASSED" = true ]; then
# Count how many threads are on CPU_DEC with NI=15
# DEC_COUNT=$(echo "$THREAD_DATA" | awk '{print $2, $3}' | grep "$CPU_DEC   15" | wc -l)
DEC_COUNT=$(echo "$THREAD_DATA" | awk -v cpu="$CPU_DEC" -v nice="15" '$2==cpu && $3==nice {count++} END {print count+0}')
if [ "$DEC_COUNT" -eq "$N_THREADS" ]; then
    echo "[PASS] 3. $N_THREADS Decryptor Threads on CPU $CPU_DEC with Nice=15 (+10)"
    SCORE=$((SCORE + 10))
    TEST3_PASSED=true
else
    echo "[FAIL] 3. Decryptor Scheduling. Expected $N_THREADS threads on Core $CPU_DEC with Nice 15, found $DEC_COUNT."
    TEST3_PASSED=false
fi
else
    echo "[SKIP] 3. Decryptor Scheduling (previous test failed)"
    TEST3_PASSED=false
fi

# Wait for the main process to finish its execution naturally, but enforce a timeout to prevent hanging if something goes wrong


# TEST 4: Decryption Success / Mutex handling (30 pts)
if [ "$TEST3_PASSED" = true ]; then
    echo "Waiting for program to finish..."
    timeout=10
    elapsed=0
    while kill -0 $PID 2>/dev/null && [ $elapsed -lt $timeout ]; do
        echo "Still waiting... (elapsed: ${elapsed}s / ${timeout}s)"
        sleep 1
        elapsed=$((elapsed + 1))
    done

    if kill -0 $PID 2>/dev/null; then
        echo -e "${RED}Timeout reached. Killing sensor.${NC}"
        kill -9 $PID
    else
        wait $PID
    fi

    if grep -q "Decryption successful! Key found" $OUT_FILE; then
        echo "[PASS] 4. Parallel Decryption & Synchronization Successful (+30)"
        SCORE=$((SCORE + 30))
    elif grep -q "Wrong key submitted" $OUT_FILE; then
        echo "[FAIL] 4. Wrong key found! Array/Hash logic may be flawed."
    else
        echo "[FAIL] 4. Decryption failed or timed out."
    fi
else
    echo "[SKIP] 4. Parallel Decryption (previous test failed)"
    if kill -0 $PID 2>/dev/null; then
        kill -9 $PID
    fi
fi

echo "==========================="
echo "FINAL GRADE: $SCORE / $TOTAL"
echo "==========================="

#rm -f $OUT_FILE