// rsmm::drain_in_order (src/loader/include/ui_event_order.h): one controller's
// ui:open/ui:close never reorder across threads. Built and run by
// tests/test_ui_event_order.py; exits non-zero on the first failed check.
#include "ui_event_order.h"

#include <cstdint>
#include <cstdio>
#include <vector>

struct Ev {
    bool open;
    std::uintptr_t ptr;
    std::uint32_t tid;
};

static int g_fail = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); ++g_fail; } } while (0)

static std::vector<Ev> drain(std::vector<Ev>& q, std::uint32_t tid, std::size_t* left = nullptr) {
    std::vector<Ev> out;
    std::uint32_t other = 0;
    const std::size_t n = rsmm::drain_in_order(q, tid, out, other);
    if (left) *left = n;
    return out;
}

int main() {
    // Thread A queued an open, thread B queued the close for the same ptr.
    std::vector<Ev> q = {{true, 0x10, 1}, {false, 0x10, 2}};
    std::size_t left = 0;
    CHECK(drain(q, 2, &left).empty());      // B must wait for A's open
    CHECK(left == 2);
    auto a = drain(q, 1);
    CHECK(a.size() == 1 && a[0].open);      // A delivers its open
    auto b = drain(q, 2);
    CHECK(b.size() == 1 && !b[0].open);     // then B its close
    CHECK(q.empty());

    // Another ptr is not held up, and tid 0 drains on any thread in order.
    q = {{true, 0x10, 1}, {true, 0x20, 2}, {false, 0x10, 0}, {false, 0x20, 0}};
    auto c = drain(q, 2);
    CHECK(c.size() == 2 && c[0].ptr == 0x20 && c[0].open && c[1].ptr == 0x20 && !c[1].open);
    CHECK(q.size() == 2);                   // 0x10's open and its tid-0 close wait for A
    auto d = drain(q, 1);
    CHECK(d.size() == 2 && d[0].open && !d[1].open);

    if (g_fail == 0) std::printf("ok\n");
    return g_fail == 0 ? 0 : 1;
}
