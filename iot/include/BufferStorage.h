#pragma once
#include "DataProcessor.h"
#include "config.h"

class BufferStorage {
public:
    BufferStorage();
    bool push(const TelemetryPacket& packet);
    bool isEmpty() const;
    size_t size() const;
    void clear();
    size_t copyAll(TelemetryPacket* dest, size_t maxItems) const;

private:
    TelemetryPacket _buffer[MAX_BUFFER_SIZE];
    size_t _head;
    size_t _tail;
    size_t _count;
};