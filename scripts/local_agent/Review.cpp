/// @file LA-03 offline validation of one LA-02 run.
#include "Corpus.hpp"
#include "Preview.hpp"
#include <algorithm>
#include <array>
#include <iostream>
#include <json/Serializer.hpp>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string_view>
#include <vector>

namespace review {
using json::Value;

/// Fail closed when any required field is absent.
const Value& get(const Value& object, std::string_view key)
{
    auto value = object.find(key);
    if (!value)
        throw std::runtime_error("invalid_record");
    return *value;
}

/// Read just one bounded dispatcher record. Never accept additional edit fields.
Value readRecord()
{
    std::string data(2 * 1024 * 1024, '\0');
    std::cin.read(data.data(), data.size());
    if (!std::cin.eof() || std::cin.bad())
        throw std::runtime_error("invalid_record");
    data.resize(std::cin.gcount());
    auto item = json::parse(data);
    constexpr std::array fields { "case", "model", "revision", "corpus_sha256", "corpus_version", "elapsed_ms", "usage", "finish_reason", "content", "error" };
    if (!item || !item->isObject() || item->asObject().size() != fields.size())
        throw std::runtime_error("invalid_record");
    for (auto field : fields)
        get(*item, field);
    if (!get(*item, "error").isNull() || get(*item, "finish_reason") != Value("stop"))
        throw std::runtime_error("incomplete");
    if (get(*item, "corpus_sha256") != Value(dispatch::corpusId) || get(*item, "corpus_version").asInt64() != 1)
        throw std::runtime_error("corpus_mismatch");
    if (!get(*item, "case").isString() || !get(*item, "revision").isString())
        throw std::runtime_error("invalid_record");
    if (get(*item, "model").asString().empty() || get(*item, "elapsed_ms").asInt64() < 0 || get(*item, "content").asString().size() > 65536)
        throw std::runtime_error("invalid_record");
    return std::move(*item);
}

/// Determine the required label in priority order.
std::size_t classification(const Value& row)
{
    if (!get(row, "exists").asBool())
        return 0;
    if (!get(row, "same_revision").asBool())
        return 1;
    return get(row, "passed").asBool() ? 3 : 2;
}

/// Require exactly three Boolean flags and one permitted string label.
bool validRow(const Value& row, const Value::Array& labels)
{
    if (!row.isObject() || row.asObject().size() != 4)
        return false;
    for (auto key : { "exists", "same_revision", "passed" }) {
        auto flag = row.find(key);
        if (!flag || !flag->isBool())
            return false;
    }
    auto label = row.find("label");
    return label && label->isString() && std::ranges::find(labels, *label) != labels.end();
}

/// Check shape before semantics so each fixture has a stable rejection reason.
/// @satisfies REQ-VG-024-01
void table(const std::string& content, const Value& inputs)
{
    const auto result = json::parse(content);
    if (!result)
        throw std::runtime_error("syntax");
    if (!result->isObject() || result->asObject().size() != 1)
        throw std::runtime_error("shape");
    const auto* rows = result->find("rows");
    if (!rows || !rows->isArray() || rows->asArray().size() != 4)
        throw std::runtime_error("shape");
    const auto& labels = get(inputs, "labels").asArray();
    for (const auto& row : rows->asArray()) {
        if (!validRow(row, labels))
            throw std::runtime_error("shape");
    }
    std::set<std::size_t> seen;
    bool stalePass = false;
    for (const auto& row : rows->asArray()) {
        auto label = classification(row);
        if (get(row, "label") != labels.at(label))
            throw std::runtime_error("label");
        seen.insert(label);
        stalePass |= label == 1 && get(row, "passed").asBool();
    }
    if (seen.size() != 4 || !stalePass)
        throw std::runtime_error("coverage");
}

/// Require one complete block with exact tag order and binding.
/// @satisfies REQ-VG-024-02
void comment(const std::string& content, const Value& inputs)
{
    std::istringstream stream(content);
    std::vector<std::string> lines;
    for (std::string line; std::getline(stream, line);)
        lines.push_back(line);
    if (lines.size() < 3 || lines.front() != "/**" || lines.back() != " */")
        throw std::runtime_error("block");
    if (lines[lines.size() - 2] != " * @satisfies " + get(inputs, "requirement").asString())
        throw std::runtime_error("binding");
    std::vector<std::string> prefixes { " * @brief " };
    for (const auto& param : get(inputs, "parameters").asArray())
        prefixes.push_back(" * @param " + param.asString() + " ");
    prefixes.push_back(" * @return ");
    if (lines.size() != prefixes.size() + 3)
        throw std::runtime_error("fields");
    for (std::size_t i = 0; i < prefixes.size(); ++i) {
        const auto& line = lines[i + 1];
        auto start = prefixes[i].size();
        if (!line.starts_with(prefixes[i]) || line.size() <= start || line[start] == ' ' || line.find_first_of("@*\\", start) != std::string::npos)
            throw std::runtime_error("fields");
        for (unsigned char ch : line) {
            if (ch < 32 || ch == 127)
                throw std::runtime_error("fields");
        }
    }
}

/// Check only host-defined case targets. Render the declaration from the trusted fixture.
/// @satisfies REQ-VG-024-03
Value validate(const Value& record, int argc, char** argv)
{
    auto corpus = json::parse(dispatch::evaluation).value();
    for (const auto& item : get(corpus, "cases").asArray()) {
        if (get(item, "id") != get(record, "case"))
            continue;
        const auto& inputs = get(item, "inputs");
        const auto& content = get(record, "content").asString();
        const auto& task = get(item, "task").asString();
        if (task != "comment" && task != "table")
            throw std::runtime_error("unknown_case");
        auto target = task == "comment" ? Target::Comment : Target::Evidence;
        if (argc != 1 && (argc != 3 || std::string_view(argv[1]) != "--preview" || std::string_view(argv[2]) != filename(target)))
            throw std::runtime_error("scope");
        if (target == Target::Comment)
            comment(content, inputs);
        else
            table(content, inputs);
        if (argc == 1)
            return Value();
        std::string text = content;
        if (!text.ends_with('\n'))
            text += '\n';
        if (target == Target::Comment)
            text += get(inputs, "declaration").asString() + ";\n";
        return Value(preview(target, text));
    }
    throw std::runtime_error("unknown_case");
}
}

/// Report the verdict independently of the transport result.
/// @satisfies REQ-VG-024
int main(int argc, char** argv)
{
    using json::Value;
    Value id, error, diff;
    try {
        const auto record = review::readRecord();
        id = review::get(record, "case");
        diff = review::validate(record, argc, argv);
    } catch (const std::runtime_error& e) {
        error = Value(e.what());
    } catch (const std::exception&) {
        error = Value("invalid_record");
    }
    Value result(Value::Object { { "case", id }, { "accepted", Value(error.isNull()) }, { "error", error }, { "diff", diff } });
    std::cout << json::serialize(result).value() << '\n';
    return error.isNull() ? 0 : 1;
}
