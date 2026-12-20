// Persistent, batched producer for the independent Lean checker.
// The binary input stream contains native uint32 words. Each output line
// contains repair count, denominator and one numerator per program.
#include <gmpxx.h>
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <iostream>
#include <set>
#include <sstream>
#include <stdexcept>
#include <thread>
#include <vector>

using Z = mpz_class;
using Row = std::vector<Z>;
using Matrix = std::vector<Row>;
using Words = std::vector<uint32_t>;

static Words read_words(size_t size) {
    Words words(size);
    if (!std::cin.read(reinterpret_cast<char *>(words.data()), size * sizeof(uint32_t)))
        throw std::runtime_error("truncated input");
    return words;
}

// Remove the common power of two from each input block. This keeps Gram
// determinants small. Restore the difference of exponents after the solve.
static int shift(uint32_t w) { return std::max(0, int(w >> 23) - 1); }
static int base(const uint32_t *words, int count) {
    int b = 253;
    for (int i = 0; i < count; ++i) {
        if (words[i] >= 0x7f800000) throw std::runtime_error("invalid binary32");
        if (words[i]) b = std::min(b, shift(words[i]));
    }
    return b;
}
static Z decode(uint32_t w, int b) {
    if (!w) return 0;
    Z m = (w & 8388607u) + ((w >> 23) ? 8388608u : 0u);
    return m << (shift(w) - b);
}

static void divide(Z &value, const Z &divisor) {
    if (!mpz_divisible_p(value.get_mpz_t(), divisor.get_mpz_t()))
        throw std::runtime_error("inexact Bareiss division");
    mpz_divexact(value.get_mpz_t(), value.get_mpz_t(), divisor.get_mpz_t());
}

// Positive leading pivots certify full column rank on the full Gram matrix.
// Every principal submatrix then admits the same elimination without swaps.
static Z eliminate(Matrix &m) {
    Z previous = 1;
    for (size_t j = 0; j < m.size(); ++j) {
        Z pivot = m[j][j];
        if (pivot <= 0) throw std::runtime_error("rank deficient decoder");
        for (size_t i = j + 1; i < m.size(); ++i)
            for (size_t u = j + 1; u < m[i].size(); ++u) {
                Z &v = m[i][u];
                v = v * pivot - m[i][j] * m[j][u];
                divide(v, previous);
            }
        previous = pivot;
    }
    return previous;
}

struct Bank {
    int p, k, b;
    Matrix a, gram;

    Bank(int features, int programs, const Words &words)
        : p(features), k(programs), b(base(words.data(), p*k)),
          a(p, Row(k)), gram(k, Row(k)) {
        for (int i = 0; i < p; ++i) {
            for (int j = 0; j < k; ++j) a[i][j] = decode(words[i*k+j], b);
            for (int j = 0; j < k; ++j)
                for (int l = 0; l < k; ++l) gram[j][l] += a[i][j] * a[i][l];
        }
        Matrix copy = gram;
        eliminate(copy);
    }

    std::string solve(const uint32_t *x, uint32_t mask) const {
        const int c = base(x, p);
        Row rhs(k);
        for (int i = 0; i < p; ++i) if (x[i]) {
            Z value = decode(x[i], c);
            for (int j = 0; j < k; ++j) rhs[j] += value * a[i][j];
        }
        // A bad proposal can drop a negative primal or add a negative dual.
        // Only exact signs drive repair. Reject cycles instead of guessing.
        std::set<uint32_t> seen;
        while (seen.insert(mask).second && seen.size() <= size_t(4*k+1)) {
            std::vector<int> active;
            for (int j = 0; j < k; ++j) if ((mask >> j) & 1u) active.push_back(j);
            const int n = int(active.size());
            Matrix m(n, Row(n+1));
            for (int j = 0; j < n; ++j) {
                for (int l = 0; l < n; ++l) m[j][l] = gram[active[j]][active[l]];
                m[j][n] = rhs[active[j]];
            }
            Z d = eliminate(m);
            Row z(k);
            for (int j = n-1; j >= 0; --j) {
                Z &v = z[active[j]];
                v = m[j][n] * d;
                for (int l = j+1; l < n; ++l) v -= m[j][l] * z[active[l]];
                divide(v, m[j][j]);
            }
            int flip = -1;
            for (int j = 0; j < k; ++j) if (z[j] < 0) { flip = j; break; }
            if (flip < 0) for (int j = 0; j < k; ++j) {
                Z g = -rhs[j] * d;
                for (int l : active) g += gram[j][l] * z[l];
                if (z[j] != 0 && g != 0) throw std::runtime_error("complementarity");
                if (g < 0) { flip = j; break; }
            }
            if (flip >= 0) { mask ^= 1u << flip; continue; }
            d <<= std::max(0, b-c);
            std::ostringstream out;
            out << seen.size()-1 << ' ' << d;
            for (Z &v : z) { v <<= std::max(0, c-b); out << ' ' << v; }
            return out.str();
        }
        throw std::runtime_error("support repair failed");
    }
};

int main() try {
    std::ios::sync_with_stdio(false);
    auto header = read_words(3);
    int p = header[0], k = header[1], workers = header[2];
    if (p < k || k < 1 || k > 32 || p > 4096 || workers < 1 || workers > 256)
        throw std::runtime_error("invalid bank dimensions");
    Bank bank(p, k, read_words(p*k));
    for (;;) {
        int n = read_words(1)[0];
        if (n == 0) return 0;
        if (n < 0 || n > 8192) throw std::runtime_error("invalid batch size");
        auto masks = read_words(n), cells = read_words(n*p);
        std::vector<std::string> lines(n);
        std::atomic<int> next{0};
        std::vector<std::thread> pool;
        for (int w = 0; w < std::min(workers, n); ++w) pool.emplace_back([&]() {
            for (int i; (i = next++) < n;) {
                try { lines[i] = bank.solve(&cells[i*p], masks[i]); }
                catch (const std::exception &e) { lines[i] = std::string("ERROR ") + e.what(); }
            }
        });
        for (auto &worker : pool) worker.join();
        for (const auto &line : lines) std::cout << line << '\n';
        std::cout.flush();
    }
} catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
}
