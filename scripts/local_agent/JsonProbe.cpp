/// @file Read bounded JSON fixtures from the qualification harness.
#include <iostream>
#include <json/Serializer.hpp>
#include <string>

/// Report the value or the library diagnostic for each fixture.
/// @satisfies REQ-VG-029-03
int main()
{
    std::string line;
    for (int index = 0; index < 3; ++index) {
        if (!std::getline(std::cin, line) || line.size() > 512)
            return 1;
        const auto parsed = json::parse(line);
        if (parsed) {
            std::cout << json::serialize(*parsed).value() << '\n';
        } else {
            const auto& error = parsed.error();
            std::cout << "error " << error.offset << ' ' << json::describeParseError(error.code) << '\n';
        }
    }
    return std::cin.peek() == std::char_traits<char>::eof() ? 0 : 1;
}
