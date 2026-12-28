#include "Batch.hpp"
#include <fstream>
#include <iostream>
#include <unistd.h>

namespace {
/// Decode one value under the admitted module schema.
/// @satisfies REQ-VG-036-02
wsbc::HostValue receive(const wsbc::BcModule& module, const std::string& type)
{
    std::string line;
    std::string error;
    wsbc::JsonValue json;
    wsbc::HostValue result;
    if (!std::getline(std::cin, line) || !wsbc::parseJson(line, json, error)
        || !wsbc::decodeHostJson(json, module, type, result, error)) {
        throw std::runtime_error("invalid_data");
    }
    return result;
}

/// Bind only the declared operations. The parent retains all directory handles.
/// @satisfies REQ-VG-036-01
wsbc::HostCap bindHost(const wsbc::BcModule& module, const std::string& name, std::initializer_list<std::string> ops)
{
    wsbc::HostCap host;
    host.meta = { name, true, {} };
    for (const auto& op : ops) {
        std::get<2>(host.meta).emplace_back(op, true, true);
    }
    host.cb = [&module, name](const std::string& op, const std::vector<wsbc::HostValue>& args) {
        const auto* signature = wsbc::vmTranscriptOp(module, { { name, name } }, name, op);
        if (!signature || std::get<1>(*signature).size() != args.size()) {
            throw std::runtime_error("invalid_data");
        }
        std::cout << "{\"cap\":" << wsbc::formatJsonStr(name) << ",\"op\":" << wsbc::formatJsonStr(op) << ",\"args\":[";
        for (std::size_t i = 0; i < args.size(); ++i) {
            const auto type = std::get<1>(*signature).at(i);
            std::cout << (i ? "," : "") << wsbc::encodeHostJson(module, module.types.at(type).first, args.at(i));
        }
        std::cout << "]}" << std::endl;
        return receive(module, module.types.at(std::get<2>(*signature)).first);
    };
    return host;
}
}

/// Run one invocation per process. Reject invalid modules before requesting any grants.
/// @satisfies REQ-VG-036-02
int main(int argc, char** argv)
try {
    alarm(30);
    if (argc != 2) {
        return 2;
    }
    std::ifstream file(argv[1], std::ios::binary);
    const std::string bytes(std::istreambuf_iterator<char> { file }, {});
    wsbc::BcModule module;
    std::string error;
    if (!wsbc::decodeBytecodeModule(bytes, module, error) || !wsbc::verifyBytecodeModule(module, error)) {
        return 2;
    }
    wsbc::Runtime runtime(bytes);
    const std::vector<wsbc::HostValue> args { receive(module, "[text]"), wsbc::capability("History"),
        wsbc::capability("Codec"), wsbc::capability("Format") };
    const auto outcome = runtime.invoke("report", args,
        { { "History", bindHost(module, "History", { "open", "read" }) },
            { "Codec", bindHost(module, "Codec", { "decode" }) },
            { "Format", bindHost(module, "Format", { "decimal", "trim", "canonical", "diagnostic" }) } });
    if (std::get<0>(outcome.result)) {
        std::cout << "{\"done\":" << wsbc::encodeHostJson(module, "Outcome", std::get<2>(outcome.result)) << "}" << std::endl;
    } else {
        std::cout << "{\"error\":" << wsbc::formatJsonStr(std::get<1>(outcome.result)) << "}" << std::endl;
    }
    return 0;
} catch (const std::exception&) {
    return 2;
}
