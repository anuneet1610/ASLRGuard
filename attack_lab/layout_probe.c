#define _POSIX_C_SOURCE 200809L

#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

int main(void)
{
    int stack_value = 42;
    void *heap_value = malloc(64);
    void *mapped_value = mmap(NULL, 4096, PROT_READ | PROT_WRITE,
                              MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);

    if (heap_value == NULL || mapped_value == MAP_FAILED) {
        perror("allocation");
        return 1;
    }

    printf("READY main=%p stack=%p heap=%p mmap=%p pid=%ld\n",
           (void *)main, (void *)&stack_value, heap_value, mapped_value,
           (long)getpid());
    fflush(stdout);

    /* Stay alive so the runner has time to read /proc/<pid>/maps. */
    struct timespec delay = {.tv_sec = 30, .tv_nsec = 0};
    nanosleep(&delay, NULL);

    munmap(mapped_value, 4096);
    free(heap_value);
    return 0;
}
