#pragma once
// The rule hook_ui_state.cpp uses to drain its pending ui:open/ui:close queue.
// Kept free of game and Windows headers so tests/cpp/test_ui_event_order.cpp
// builds it with a plain g++.
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace rsmm {

// Moves into `out`, in queued order, every event thread `tid` may deliver now:
// its own and tid 0 (any thread), unless an earlier event for the same ptr is
// held for another thread, so one controller's events never reorder. Returns
// how many stay queued; `other` is set to the first thread holding one.
template <class Event, class Tid>
std::size_t drain_in_order(std::vector<Event>& pending, Tid tid, std::vector<Event>& out,
                           Tid& other) {
    std::size_t left = 0;
    std::vector<std::uintptr_t> held;   // ptrs with an earlier event held back
    for (auto it = pending.begin(); it != pending.end();) {
        const bool blocked = std::find(held.begin(), held.end(), it->ptr) != held.end();
        if (!blocked && (it->tid == tid || it->tid == 0)) {
            out.push_back(*it);
            it = pending.erase(it);
        } else {
            if (!blocked) held.push_back(it->ptr);
            if (left == 0) other = it->tid;
            ++left;
            ++it;
        }
    }
    return left;
}

} // namespace rsmm
