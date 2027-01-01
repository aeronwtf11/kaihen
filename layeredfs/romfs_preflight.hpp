// SPDX-License-Identifier: GPL-2.0-only
#pragma once

#include <cstring>

extern "C" {
#include "romfs_path.h"
}

namespace LayeredFs {

enum class RequiredPathStatus {
    Present, Missing, InvalidPath, InvalidRomfs, ReadFailed
};

// Check only paths the mod author declares to be replacements. A mod may
// legitimately introduce other files; that is deliberately not checked here.
inline RequiredPathStatus checkRequiredPath(const RomfsReader& reader,
                                            const char* path) {
    if (!path || path[0] != '/' || path[1] == '\0' ||
        std::strlen(path) >= 0x301)
        return RequiredPathStatus::InvalidPath;
    const char* component = path + 1;
    for (const char* p = component; ; ++p) {
        if (*p == '/' || *p == '\0') {
            const auto length = p - component;
            if (length == 0 || length > 240 ||
                (length == 1 && component[0] == '.') ||
                (length == 2 && component[0] == '.' && component[1] == '.'))
                return RequiredPathStatus::InvalidPath;
            if (!*p) break;
            component = p + 1;
        } else if (static_cast<unsigned char>(*p) < 0x20 || *p == '\\' ||
                   static_cast<unsigned char>(*p) == 0x7f) {
            return RequiredPathStatus::InvalidPath;
        }
    }
    uint64_t offset = 0, size = 0;
    const int result = romfsResolvePath(&reader, path, &offset, &size);
    if (!result) return RequiredPathStatus::Present;
    if (result == -2) return RequiredPathStatus::Missing;
    if (result > 0) return RequiredPathStatus::ReadFailed;
    return RequiredPathStatus::InvalidRomfs;
}

} // namespace LayeredFs
