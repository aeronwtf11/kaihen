// SPDX-License-Identifier: GPL-2.0-only
// Host-only, read-only check of an already available RomFS image.
#include "romfs_preflight.hpp"

#include <fstream>
#include <iostream>
#include <limits>

namespace {

int readImage(void* context, uint64_t offset, void* output, size_t size) {
    auto& input = *static_cast<std::ifstream*>(context);
    if (offset > static_cast<uint64_t>(
                     std::numeric_limits<std::streamoff>::max()) ||
        size > static_cast<uint64_t>(
                   std::numeric_limits<std::streamsize>::max()))
        return 1;
    input.seekg(static_cast<std::streamoff>(offset), std::ios::beg);
    if (!input) return 1;
    input.read(static_cast<char*>(output), static_cast<std::streamsize>(size));
    return input ? 0 : 1;
}

} // namespace

int main(int argc, char** argv) {
    using LayeredFs::RequiredPathStatus;
    if (argc < 3) {
        std::cerr << "usage: romfs-preflight BASE_IMAGE /required/path ...\n";
        return 2;
    }
    std::ifstream input(argv[1], std::ios::binary | std::ios::ate);
    const auto size = input.tellg();
    if (!input || size < 0) {
        std::cerr << "cannot open base image\n";
        return 2;
    }
    const RomfsReader reader = {&input, static_cast<uint64_t>(size), readImage};
    RomfsLayout layout{};
    if (romfsReadLayout(&reader, &layout) != 0) {
        std::cerr << "invalid or unreadable RomFS header\n";
        return 2;
    }

    bool missing = false;
    bool error = false;
    for (int i = 2; i < argc; ++i) {
        const auto status = LayeredFs::checkRequiredPath(reader, argv[i]);
        switch (status) {
        case RequiredPathStatus::Present:
            std::cout << "present: " << argv[i] << '\n';
            break;
        case RequiredPathStatus::Missing:
            std::cout << "missing: " << argv[i] << '\n';
            missing = true;
            break;
        case RequiredPathStatus::InvalidPath:
            // Avoid echoing invalid paths, which can contain control bytes.
            std::cerr << "invalid required path at argument " << i << '\n';
            error = true;
            break;
        default:
            std::cerr << "invalid or unreadable RomFS metadata at argument "
                      << i << '\n';
            error = true;
            break;
        }
        if (error) break;
    }
    if (error) return 2;
    if (missing) {
        std::cerr << "required replacement paths are absent; check the base "
                     "image and version before using this mod\n";
        return 1;
    }
    return 0;
}
