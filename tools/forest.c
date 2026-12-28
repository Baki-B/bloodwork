/* The trees of src/bloodwork/forest.py once more, in C. The package does without a compiler. Teaching the judge takes 54,000 exams,
   and that is a quarter of an hour with this file and most of a day without it. build_judge.py compiles it when it can. */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef struct { int feature, cut, left; } Node;
typedef struct { int node, from, to, depth; } Task;

static uint64_t next(uint64_t *s) {                       /* splitmix64 */
    uint64_t z = (*s += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}
static double chance(uint64_t *s) { return (next(s) >> 11) * (1.0 / 9007199254740992.0); }
static int below(uint64_t *s, int n) { return (int)(((next(s) >> 32) * (uint64_t)n) >> 32); }
static int goes_left(const int16_t *x, int row, int cut, int named) { return named ? x[row] == cut : x[row] <= cut; }

/* X: p columns of n rows. y: the class of every row, and its number when classes is 0. said: n rows of votes, count: how many trees were asked. */
void votes(const int16_t *X, const uint8_t *category, const int32_t *y, const double *number, int n, int p, int classes, double share, int trees,
           int tries, int depth, uint64_t seed, double *said, double *count) {
    int K = classes ? classes : 1;
    int *L = malloc(sizeof(int) * n), *right = malloc(sizeof(int) * n), *learns = malloc(sizeof(int) * n);
    uint8_t *mask = malloc(n);
    Node *tree = malloc(sizeof(Node) * (2 * n + 4));
    Task *todo = malloc(sizeof(Task) * (2 * n + 4));
    double *answer = malloc(sizeof(double) * K * (2 * n + 4)), *weight = malloc(sizeof(double) * K), *total = malloc(sizeof(double) * K), *there = malloc(sizeof(double) * K);
    uint64_t s = seed * 7919 + 13;
    for (int t = 0; t < trees; t++) {
        int m = 0;
        for (int i = 0; i < n; i++) if ((mask[i] = chance(&s) < share)) learns[m++] = i;
        if (m < 4) continue;
        for (int i = 0; i < m; i++) L[i] = learns[below(&s, m)];
        if (classes) {                                    /* every class weighs the same, however rare it is */
            for (int k = 0; k < K; k++) weight[k] = 0;
            for (int i = 0; i < m; i++) weight[y[L[i]]]++;
            for (int k = 0; k < K; k++) weight[k] = (double)m / K / fmax(weight[k], 1);
        }
        int nodes = 1, open = 1;
        todo[0] = (Task){0, 0, m, 0};
        while (open) {
            Task now = todo[--open];
            int size = now.to - now.from, feature = -1, cut = 0;
            double mass = 0, own = 0, squares = 0, best = 1e-9;
            for (int k = 0; k < K; k++) total[k] = 0;
            for (int i = now.from; i < now.to; i++) {
                double v = classes ? weight[y[L[i]]] : number[L[i]];
                total[classes ? y[L[i]] : 0] += v;
                squares += v * v;
            }
            for (int k = 0; k < K; k++) { mass += total[k]; own += total[k] * total[k]; }
            if (!classes) mass = size;
            own /= fmax(mass, 1e-9);
            for (int k = 0; k < K; k++) answer[now.node * K + k] = total[k] / fmax(mass, 1e-9);
            tree[now.node].feature = -1;
            if (size < 4 || (classes ? mass : squares) - own <= 1e-9 || now.depth >= depth - 1) continue;
            for (int q = 0; q < tries; q++) {             /* a random column, cut at the value of a random row */
                int f = below(&s, p), few = 0;
                const int16_t *x = X + (size_t)f * n;
                int c = x[L[now.from + below(&s, size)]];
                for (int k = 0; k < K; k++) there[k] = 0;
                for (int i = now.from; i < now.to; i++) {
                    int left = goes_left(x, L[i], c, category[f]);
                    few += left;
                    there[classes ? y[L[i]] : 0] += left * (classes ? weight[y[L[i]]] : number[L[i]]);
                }
                if (few < 2 || size - few < 2) continue;
                double a = 0, b = 0, w = 0;
                for (int k = 0; k < K; k++) { w += there[k]; a += there[k] * there[k]; b += (total[k] - there[k]) * (total[k] - there[k]); }
                if (!classes) w = few;
                double gain = a / fmax(w, 1e-9) + b / fmax(mass - w, 1e-9) - own;
                if (gain > best + 1e-12) { best = gain; feature = f; cut = c; }
            }
            if (feature < 0) continue;
            int u = now.from, v = 0;
            for (int i = now.from; i < now.to; i++)
                if (goes_left(X + (size_t)feature * n, L[i], cut, category[feature])) L[u++] = L[i]; else right[v++] = L[i];
            memcpy(L + u, right, sizeof(int) * v);
            tree[now.node] = (Node){feature, cut, nodes};
            todo[open++] = (Task){nodes, now.from, u, now.depth + 1};
            todo[open++] = (Task){nodes + 1, u, now.to, now.depth + 1};
            nodes += 2;
        }
        for (int i = 0; i < n; i++) if (!mask[i]) {
            int a = 0;
            while (tree[a].feature >= 0) a = tree[a].left + !goes_left(X + (size_t)tree[a].feature * n, i, tree[a].cut, category[tree[a].feature]);
            for (int k = 0; k < K; k++) said[(size_t)i * K + k] += answer[a * K + k];
            count[i]++;
        }
    }
    free(L); free(right); free(learns); free(mask); free(tree); free(todo); free(answer); free(weight); free(total); free(there);
}
