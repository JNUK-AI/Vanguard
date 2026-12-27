#pragma once
#include <string>

namespace review {
/// Host-owned results. No user path crosses the worktree boundary.
enum class Target {
    Evidence, ///< Evidence classification rows.
    Comment ///< Comment attached to the fixed declaration.
};

/// Return the only authorised target for this case.
const char* filename(Target target);

/// Materialise the checked result in a temporary Git worktree and return its diff.
std::string preview(Target target, const std::string& text);
}
