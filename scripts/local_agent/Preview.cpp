/// @file Preview a validated addition without registering worktrees in the source repository.
#include "Preview.hpp"
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <fcntl.h>
#include <filesystem>
#include <memory>
#include <stdexcept>
#include <sys/wait.h>
#include <unistd.h>
#include <vector>

namespace review {
namespace fs = std::filesystem;

const char* filename(Target target)
{
    return target == Target::Comment ? "Review.hpp" : "Evidence.json";
}

/// Keep Git metadata and the detached checkout under a private temporary directory.
class Temporary {
public:
    /// Allocate a unique directory with owner-only access.
    Temporary()
    {
        char path[] = "/tmp/vanguard-preview-XXXXXX";
        if (!mkdtemp(path))
            throw std::runtime_error("temporary_directory");
        root = path;
    }
    Temporary(const Temporary&) = delete;
    Temporary& operator=(const Temporary&) = delete;

    /// Remove only the directory created by this instance, including on failures.
    ~Temporary()
    {
        std::error_code ignored;
        fs::remove_all(root, ignored);
    }
    fs::path root; ///< Private parent for the clone and linked worktree.
};

/// Run only fixed Git operations without shell evaluation or inherited Git options.
std::string git(std::vector<std::string> args, int expected = 0)
{
    std::unique_ptr<FILE, int (*)(FILE*)> output(std::tmpfile(), std::fclose);
    if (!output)
        throw std::runtime_error("local_io");
    std::vector<const char*> command { GIT_PROGRAM, "-c", "core.hooksPath=/dev/null" };
    for (const auto& arg : args)
        command.push_back(arg.c_str());
    command.push_back(nullptr);
    const char* environment[] = { "PATH=/usr/bin:/bin", "GIT_CONFIG_NOSYSTEM=1", "GIT_CONFIG_GLOBAL=/dev/null", "GIT_TERMINAL_PROMPT=0", nullptr };
    auto pid = fork();
    if (pid < 0)
        throw std::runtime_error("spawn_failed");
    if (pid == 0) {
        if (dup2(fileno(output.get()), STDOUT_FILENO) < 0)
            _exit(127);
        execve(GIT_PROGRAM, const_cast<char* const*>(command.data()), const_cast<char* const*>(environment));
        _exit(127);
    }
    int status { };
    while (waitpid(pid, &status, 0) < 0) {
        if (errno != EINTR)
            throw std::runtime_error("wait_failed");
    }
    if (!WIFEXITED(status) || WEXITSTATUS(status) != expected)
        throw std::runtime_error("worktree_failed");
    std::rewind(output.get());
    std::string data(262144, '\0');
    data.resize(std::fread(data.data(), 1, data.size(), output.get()));
    if (!std::feof(output.get()))
        throw std::runtime_error("diff_too_large");
    return data;
}

/// Never follow or overwrite an existing checkout entry.
void create(const fs::path& path, const std::string& text)
{
    const auto fd = open(path.c_str(), O_CREAT | O_EXCL | O_WRONLY | O_NOFOLLOW, 0600);
    if (fd < 0)
        throw std::runtime_error("scope");
    auto written = write(fd, text.data(), text.size());
    if (close(fd) != 0 || written != static_cast<ssize_t>(text.size()))
        throw std::runtime_error("local_io");
}

/// @satisfies REQ-VG-024-04
std::string preview(Target target, const std::string& text)
{
    Temporary temp;
    const auto bare = (temp.root / "base.git").string();
    const auto tree = (temp.root / "tree").string();
    git({ "clone", "--quiet", "--bare", "--shared", "--", ".", bare });
    git({ "-C", bare, "worktree", "add", "--quiet", "--detach", tree, "HEAD" });
    const auto file = filename(target);
    create(fs::path(tree) / file, text);
    auto diff = git({ "-C", tree, "diff", "--no-index", "--no-ext-diff", "--no-textconv", "--", "/dev/null", file }, 1);
    if (diff.empty())
        throw std::runtime_error("empty_diff");
    return diff;
}
}
