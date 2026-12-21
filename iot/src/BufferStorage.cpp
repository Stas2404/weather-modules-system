#include "BufferStorage.h"

BufferStorage::BufferStorage() : _head(0), _tail(0), _count(0) {}

bool BufferStorage::push(const TelemetryPacket& packet) {
    bool overwroteOldest = false;
    if (_count == MAX_BUFFER_SIZE) {
        // Кільцевий буфер: перезаписуємо найстаріший пакет
        _tail = (_tail + 1) % MAX_BUFFER_SIZE;
        _count--;
        overwroteOldest = true;
    }

    _buffer[_head] = packet;
    _head = (_head + 1) % MAX_BUFFER_SIZE;
    _count++;
    return !overwroteOldest;
}

bool BufferStorage::isEmpty() const {
    return _count == 0;
}

size_t BufferStorage::size() const {
    return _count;
}

void BufferStorage::clear() {
    _head = 0;
    _tail = 0;
    _count = 0;
}

size_t BufferStorage::copyAll(TelemetryPacket* dest, size_t maxItems) const {
    size_t toCopy = (_count < maxItems) ? _count : maxItems;
    size_t idx = _tail;
    for (size_t i = 0; i < toCopy; ++i) {
        dest[i] = _buffer[idx];
        idx = (idx + 1) % MAX_BUFFER_SIZE;
    }
    return toCopy;
}