#pragma once
#include "monitor.hpp"
#include <memory>

// Parentless AU views are autoreleased for the host. Embedded VST3 views
// return a retained handle that close_embedded_editor detaches and releases.
void* open_monitor_editor(void* parent, std::weak_ptr<const pitch::MonitorSnapshot> display);
void close_embedded_editor(void* view);
