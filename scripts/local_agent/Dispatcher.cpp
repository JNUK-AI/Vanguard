/// @file One-shot LA-02 inference client. No model reply executes as a command.
#include "Corpus.hpp"
#include <cerrno>
#include <charconv>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <iostream>
#include <json/Serializer.hpp>
#include <memory>
#include <stdexcept>
#include <string>
#include <string_view>
#include <sys/wait.h>
#include <unistd.h>

namespace dispatch {
using json::Value;
using Clock = std::chrono::steady_clock;
using Millis = std::chrono::milliseconds;
using File = std::unique_ptr<FILE, int (*)(FILE*)>;

/// Reject malformed records before using any response fields.
const Value& field(const Value& object, std::string_view key)
{
    const auto* value = object.find(key);
    if (!value)
        throw std::runtime_error("invalid_record");
    return *value;
}

/// Read a strictly positive limit.
std::int64_t limit(const Value& object, std::string_view key)
{
    auto value = field(object, key).asInt64();
    if (value <= 0)
        throw std::runtime_error("invalid_budget");
    return value;
}

/// Restrict corrections to fixed diagnostics. Never interpolate a previous model reply.
/// @satisfies REQ-VG-025-01
std::string conditionText(std::string_view mode, const Value& task)
{
    if (mode == "schema" && task == Value("table"))
        return { };
    if (mode.empty() || mode == "plain" || mode == "think")
        return { };
    if (mode == "example") {
        auto samples = json::parse(examples).value();
        for (const auto& sample : field(samples, "cases").asArray()) {
            if (field(sample, "task") == task)
                return "Worked example:\n" + json::serialize(field(sample, "inputs")).value() + "\n" + field(sample, "reply").asString() + "\nTask:\n";
        }
    }
    constexpr std::pair<std::string_view, std::string_view> errors[] = {
        { "fix-syntax", "Malformed JSON." },
        { "fix-shape", "Expected an object containing four rows, each with Boolean exists, same_revision, passed and a string label." },
        { "fix-label", "Labels did not respect existence, revision and outcome priority." },
        { "fix-coverage", "Missing branch or missing outdated passing test." },
        { "fix-block", "Expected exactly one Doxygen block." },
        { "fix-binding", "Expected the exact @satisfies identifier." },
        { "fix-fields", "Missing or invalid tag order or descriptions." }
    };
    for (auto [key, detail] : errors) {
        if (key == mode)
            return "Validation error: " + std::string(detail) + "\n";
    }
    throw std::runtime_error("invalid_condition");
}

/// Keep the instruction and selected inputs separate from local metadata.
/// @satisfies REQ-VG-023-02
std::string prompt(const Value& policy, std::string_view id, std::string_view mode)
{
    auto cases = json::parse(evaluation).value();
    if (field(cases, "version") != Value(std::int64_t { 1 }) || field(policy, "version") != field(cases, "version"))
        throw std::runtime_error("unsupported_version");
    for (const auto& item : field(cases, "cases").asArray()) {
        if (field(item, "id").asString() != id)
            continue;
        const auto& task = field(field(policy, "tasks"), field(item, "task").asString());
        const auto& keys = field(task, "inputs").asArray();
        const auto& inputs = field(item, "inputs");
        if (inputs.asObject().size() != keys.size())
            throw std::runtime_error("invalid_inputs");
        for (const auto& key : keys)
            field(inputs, key.asString());
        auto text = conditionText(mode, field(item, "task")) + field(task, "instruction").asString() + "\n" + json::serialize(inputs).value();
        // Reserve room for message framing. Check reported token counts separately.
        if (text.size() + 128 > static_cast<std::size_t>(limit(field(policy, "budget"), "input_tokens")))
            throw std::runtime_error("input_budget");
        return text;
    }
    throw std::runtime_error("unknown_case");
}

/// Reduce the contract deadline for quick probes. Never extend it.
Millis timeout(const Value& budget, const char* argument)
{
    auto maximum = limit(budget, "timeout_ms");
    if (!argument)
        return Millis(maximum);
    std::int64_t value { };
    const char* end = argument + std::char_traits<char>::length(argument);
    auto result = std::from_chars(argument, end, value);
    if (result.ec != std::errc { } || result.ptr != end || value <= 0 || value > maximum)
        throw std::runtime_error("invalid_timeout");
    return Millis(value);
}

/// Pass anonymous files to curl. Never invoke a shell or put prompts on the command line.
void transfer(FILE* input, FILE* output, const std::string& url, const std::string& seconds, bool post)
{
    auto pid = fork();
    if (pid < 0)
        throw std::runtime_error("spawn_failed");
    if (pid == 0) {
        if (dup2(fileno(input), STDIN_FILENO) < 0 || dup2(fileno(output), STDOUT_FILENO) < 0)
            _exit(127);
        execl(curl, curl, "--disable", "--silent", "--globoff", "--noproxy", "*", "--proto", "=http,https",
            "--max-time", seconds.c_str(), "--max-filesize", "1048576", "--write-out", "%{http_code}",
            "--header", "Content-Type: application/json", "--url", url.c_str(),
            post ? "--data-binary" : "--request", post ? "@-" : "GET", static_cast<char*>(nullptr));
        _exit(127);
    }
    int status { };
    while (waitpid(pid, &status, 0) < 0) {
        if (errno != EINTR)
            throw std::runtime_error("wait_failed");
    }
    if (!WIFEXITED(status))
        throw std::runtime_error("transport_error");
    switch (WEXITSTATUS(status)) {
    case 0:
        return;
    case 28:
        throw std::runtime_error("timeout");
    case 63:
        throw std::runtime_error("response_too_large");
    case 18:
        throw std::runtime_error("truncated");
    default:
        throw std::runtime_error("transport_error");
    }
}

/// Limit discovery and generation to one shared wall-clock budget.
/// @satisfies REQ-VG-023-04
Value request(const std::string& url, Clock::time_point deadline, const std::string& body = { })
{
    File input(std::tmpfile(), std::fclose);
    File output(std::tmpfile(), std::fclose);
    if (!input || !output || std::fwrite(body.data(), 1, body.size(), input.get()) != body.size()
        || std::fseek(input.get(), 0, SEEK_SET))
        throw std::runtime_error("local_io");
    auto remaining = std::chrono::duration_cast<Millis>(deadline - Clock::now()).count();
    if (remaining <= 0)
        throw std::runtime_error("timeout");
    transfer(input.get(), output.get(), url, std::to_string(remaining / 1000.0), !body.empty());
    if (Clock::now() >= deadline)
        throw std::runtime_error("timeout");
    std::rewind(output.get());
    std::string bytes(1048576 + 4, '\0');
    bytes.resize(std::fread(bytes.data(), 1, bytes.size(), output.get()));
    if (bytes.size() < 3 || bytes.size() == 1048580 || std::ferror(output.get()))
        throw std::runtime_error("invalid_response");
    auto status = bytes.substr(bytes.size() - 3);
    if (status != "200")
        throw std::runtime_error("http_" + status);
    bytes.resize(bytes.size() - 3);
    auto response = json::parse(bytes);
    if (!response || !response->isObject())
        throw std::runtime_error("invalid_response");
    return std::move(*response);
}

/// Require an explicit model when the endpoint offers a choice.
/// @satisfies REQ-VG-023-01
std::string selectModel(const Value& inventory, const std::string& requested)
{
    const auto& models = field(inventory, "data").asArray();
    if (requested.empty() && models.size() > 1)
        throw std::runtime_error("model_ambiguous");
    for (const auto& entry : models) {
        const auto& id = field(entry, "id").asString();
        if (!id.empty() && (requested.empty() || requested == id))
            return id;
    }
    throw std::runtime_error("model_unavailable");
}

/// Keep failure evidence separate from completed content.
/// @satisfies REQ-VG-023-03
struct Run {
    Clock::time_point start = Clock::now(); ///< Start before discovery.
    std::string id; ///< Local case identifier.
    std::string model; ///< Requested or selected model.
    Value usage; ///< Null when the server omits accounting.
    Value finish; ///< Server termination reason.
    Value content; ///< Untrusted text for later validation.

    /// Emit one machine-readable record even when the transport fails.
    int report(const char* error) const
    {
        auto ms = std::chrono::duration_cast<Millis>(Clock::now() - start).count();
        Value record(Value::Object { { "case", Value(id) }, { "model", Value(model) }, { "revision", Value(revision) }, { "corpus_sha256", Value(corpusId) },
            { "corpus_version", Value(std::int64_t { 1 }) }, { "elapsed_ms", Value(ms) }, { "usage", usage },
            { "finish_reason", finish }, { "content", content }, { "error", error ? Value(error) : Value() } });
        std::cout << json::serialize(record).value() << '\n';
        return error ? 1 : 0;
    }
};

/// Treat a token limit as an incomplete result even when the HTTP request succeeded.
void complete(Run& run, const Value& response, const Value& budget)
{
    if (const auto* model = response.find("model"); model && model->asString() != run.model)
        throw std::runtime_error("model_mismatch");
    if (const auto* usage = response.find("usage"))
        run.usage = *usage;
    const auto& choices = field(response, "choices").asArray();
    if (choices.size() != 1)
        throw std::runtime_error("invalid_response");
    const auto& choice = choices.front();
    run.finish = field(choice, "finish_reason");
    if (run.finish.asString() == "length")
        throw std::runtime_error("truncated");
    if (run.finish.asString() != "stop")
        throw std::runtime_error("incomplete");
    if (!run.usage.isNull()) {
        auto tokens = field(run.usage, "prompt_tokens").asInt64();
        auto generated = field(run.usage, "completion_tokens").asInt64();
        if (tokens < 0 || generated < 0)
            throw std::runtime_error("invalid_usage");
        if (tokens > limit(budget, "input_tokens") || generated > limit(budget, "output_tokens"))
            throw std::runtime_error("token_budget");
    }
    const auto& text = field(field(choice, "message"), "content");
    if (text.asString().empty())
        throw std::runtime_error("empty_content");
    run.content = text;
}

/// Parse an explicit endpoint. Disallow credentials, query strings and empty hosts.
std::string endpoint(std::string_view url)
{
    const auto delimiter = url.find("://");
    const auto scheme = url.substr(0, delimiter);
    if (delimiter == url.npos || (scheme != "http" && scheme != "https"))
        throw std::runtime_error("invalid_endpoint");
    const auto remainder = url.substr(delimiter + 3);
    const auto authority = remainder.substr(0, remainder.find('/'));
    if (authority.empty() || authority.starts_with(':') || authority.ends_with(':')
        || remainder.find_first_of("@?#\\ \r\n\t") != url.npos)
        throw std::runtime_error("invalid_endpoint");
    while (url.ends_with('/'))
        url.remove_suffix(1);
    return std::string(url);
}

/// Run one evaluation case with no retry.
/// @satisfies REQ-VG-023
void execute(Run& run, int argc, char** argv)
{
    if (argc < 3 || argc > 6)
        throw std::runtime_error("usage: local-dispatch BASE_URL CASE [MODEL [TIMEOUT_MS [CONDITION]]]");
    const auto base = endpoint(argv[1]);
    run.id = argv[2];
    run.model = argc >= 4 ? argv[3] : "";
    auto policy = json::parse(contract).value();
    const auto& budget = field(policy, "budget");
    auto deadline = run.start + timeout(budget, argc >= 5 ? argv[4] : nullptr);
    std::string_view mode = argc == 6 ? argv[5] : "";
    auto text = prompt(policy, run.id, mode);
    run.model = selectModel(request(base + "/models", deadline), run.model);
    Value message(Value::Object { { "role", Value("user") }, { "content", Value(text) } });
    Value::Object body { { "model", Value(run.model) }, { "messages", Value(Value::Array { message }) },
        { "max_tokens", field(budget, "output_tokens") }, { "stream", Value(false) }, { "temperature", Value(std::int64_t { 0 }) } };
    if (!mode.empty() && mode != "schema" && run.model != "Qwen4-35B-A3B-UD-Q4_K_M")
        body.emplace_back("chat_template_kwargs", Value(Value::Object { { "enable_thinking", Value(mode == "think") } }));
    if (mode == "schema")
        body.emplace_back("response_format", json::parse(evidenceFormat).value());
    complete(run, request(base + "/chat/completions", deadline, json::serialize(Value(body)).value()), budget);
}
}

/// Translate malformed server fields into a stable error.
int main(int argc, char** argv)
{
    dispatch::Run run;
    try {
        dispatch::execute(run, argc, argv);
        return run.report(nullptr);
    } catch (const std::runtime_error& error) {
        return run.report(error.what());
    } catch (const std::exception&) {
        return run.report("invalid_record");
    }
}
