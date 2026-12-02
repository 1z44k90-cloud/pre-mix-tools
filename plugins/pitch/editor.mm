#import <Cocoa/Cocoa.h>
#include "editor.hpp"
#include "config.h"

#if defined AU_API
#define MonitorView PMTPitchAUMonitorView
#else
#define MonitorView PMTPitchVSTMonitorView
#endif

namespace {
NSColor* ink() { return [NSColor colorWithCalibratedWhite:0.08 alpha:1.0]; }
NSColor* paper() {
    return [NSColor colorWithCalibratedRed:0.93 green:0.88 blue:0.75 alpha:1.0];
}
void label(NSString* text, NSPoint point, CGFloat size, NSColor* color) {
    NSFont* font = [NSFont monospacedSystemFontOfSize:size weight:NSFontWeightBold];
    [text drawAtPoint:point withAttributes:@{ NSFontAttributeName:font,
                                              NSForegroundColorAttributeName:color }];
}
}

@interface MonitorView : NSView {
@public
    std::weak_ptr<const pitch::MonitorSnapshot> source;
@private
    NSTimer* timer;
    pitch::MonitorSnapshot::Word last;
    NSTimeInterval changeTime;
}
@end

@implementation MonitorView
- (BOOL)isFlipped { return YES; }

- (void)viewDidMoveToWindow {
    [super viewDidMoveToWindow];
    [timer invalidate];
    timer = nil;
    if (self.window) {
        changeTime = [NSProcessInfo processInfo].systemUptime;
        // ARC weak capture allows a host to dispose a window independently of DSP.
        __weak MonitorView* view = self;
        timer = [NSTimer timerWithTimeInterval:0.05 repeats:YES block:^(NSTimer* t) {
            MonitorView* visible = view;
            if (visible) [visible setNeedsDisplay:YES];
            else [t invalidate];
        }];
        [[NSRunLoop mainRunLoop] addTimer:timer forMode:NSRunLoopCommonModes];
    }
}

- (void)drawRect:(NSRect)dirty {
    (void)dirty;
    [paper() setFill];
    NSRectFill(self.bounds);
    [ink() setFill];
    NSRectFill(NSInsetRect(self.bounds, 12., 12.));
    [[NSColor colorWithCalibratedRed:0.79 green:0.16 blue:0.12 alpha:1.] setFill];
    NSRectFill(NSMakeRect(24, 24, 115, 35));
    label(@"PITCH", NSMakePoint(33, 24), 27., paper());
    label(@"VOCAL MONITOR", NSMakePoint(153, 31), 17., paper());

    auto snapshot = source.lock();
    const auto word = snapshot ? snapshot->read() : 0;
    const auto reading = pitch::MonitorSnapshot::decode(word);
    const auto now = [NSProcessInfo processInfo].systemUptime;
    if (word != last) { last = word; changeTime = now; }
    const bool idle = !snapshot || now - changeTime > 0.4;
    NSString* status = @"WAITING";
    NSString* frequency = @"— Hz";
    NSString* note = @"—";
    NSString* cents = @"— ct";
    NSString* periodicity = @"—";
    if (reading.state == pitch::MonitorState::unsupported) status = @"RATE UNSUPPORTED";
    else if (idle) status = @"IDLE";
    else if (reading.state == pitch::MonitorState::unvoiced) status = @"NON-TONAL";
    else if (reading.state == pitch::MonitorState::voiced) {
        status = @"TONAL";
        frequency = [NSString stringWithFormat:@"%.1f Hz", reading.hz];
        const auto pitchNote = pitch::nearest_note(reading.hz);
        static NSString* const names[] = {@"C",@"C#",@"D",@"D#",@"E",@"F",
                                          @"F#",@"G",@"G#",@"A",@"A#",@"B"};
        note = [NSString stringWithFormat:@"%@%d", names[pitchNote.midi % 12], pitchNote.midi / 12 - 1];
        cents = [NSString stringWithFormat:@"%+.1f ct", pitchNote.cents];
        periodicity = [NSString stringWithFormat:@"%.1f%%", reading.periodicity * 100.];
    }
    label(status, NSMakePoint(28, 78), 17., paper());
    label(frequency, NSMakePoint(28, 115), 35., paper());
    label(note, NSMakePoint(28, 175), 32., paper());
    label(cents, NSMakePoint(165, 181), 23., paper());
    label([@"PERIODICITY  " stringByAppendingString:periodicity], NSMakePoint(28, 236), 16., paper());
    label(@"A4 440 Hz", NSMakePoint(355, 236), 16., paper());
}
@end

void* open_monitor_editor(void* parent, std::weak_ptr<const pitch::MonitorSnapshot> display) {
    MonitorView* view = [[MonitorView alloc] initWithFrame:NSMakeRect(0, 0, PLUG_WIDTH, PLUG_HEIGHT)];
    view->source = std::move(display);
    if (parent) {
        [(__bridge NSView*)parent addSubview:view];
        return (__bridge_retained void*)view;
    }
    // Match the AU Cocoa factory's +0 return convention across the void* boundary.
    return (void*)CFAutorelease(CFBridgingRetain(view));
}
void close_embedded_editor(void* handle) {
    if (handle) {
        NSView* view = CFBridgingRelease(handle);
        [view removeFromSuperview];
    }
}
