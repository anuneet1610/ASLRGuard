#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <sys/personality.h>

int main(int argc, char *argv[])
{
    if (argc < 3) {
        fprintf(stderr,
                "Usage: %s --aslr=on|off PROGRAM [ARGS...]\n",
                argv[0]);
        return 2;
    }

    int disable_aslr;
    if (strcmp(argv[1], "--aslr=off") == 0) {
        disable_aslr = 1;
    } else if (strcmp(argv[1], "--aslr=on") == 0) {
        disable_aslr = 0;
    } else {
        fprintf(stderr, "Expected --aslr=on or --aslr=off\n");
        return 2;
    }

    int current = personality(0xffffffffUL);
    if (current == -1) {
        perror("personality query");
        return 1;
    }

    unsigned long desired = (unsigned long)current;
    if (disable_aslr) {
        desired |= ADDR_NO_RANDOMIZE;
    } else {
        desired &= ~((unsigned long)ADDR_NO_RANDOMIZE);
    }

    if (personality(desired) == -1) {
        perror("personality set");
        return 1;
    }

    execvp(argv[2], &argv[2]);
    perror("execvp");
    return errno == ENOENT ? 127 : 126;
}
