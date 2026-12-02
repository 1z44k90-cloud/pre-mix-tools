// Short Core Audio instrument check. CSV on stdout, metadata on stderr.
#include "nacf.hpp"
#include <CoreAudio/CoreAudio.h>
#include <CoreFoundation/CoreFoundation.h>
#include <mach/mach_time.h>
#include <time.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <thread>
#include <vector>

namespace {
constexpr UInt32 rate = 44100, block = 64;
constexpr size_t capacity = 2 * 5 * rate / block;
using namespace std::chrono_literals;

AudioObjectPropertyAddress address(AudioObjectPropertySelector sel,
    AudioObjectPropertyScope scope = kAudioObjectPropertyScopeGlobal) {
    return {sel, scope, kAudioObjectPropertyElementMain};
}
template<class T> bool get(AudioObjectID id, AudioObjectPropertyAddress prop, T& value) {
    UInt32 bytes = sizeof(value);
    return AudioObjectGetPropertyData(id, &prop, 0, nullptr, &bytes, &value) == noErr && bytes == sizeof(value);
}
template<class T> bool request(AudioObjectID id, AudioObjectPropertyAddress prop, T target) {
    T actual{};
    if (get(id, prop, actual) && actual == target) return true;
    if (AudioObjectSetPropertyData(id, &prop, 0, nullptr, sizeof(T), &target) != noErr) return false;
    for (int i=0; i<100; ++i) {
        if (get(id, prop, actual) && actual == target) return true;
        std::this_thread::sleep_for(20ms);
    }
    return false;
}
void deviceString(AudioObjectID id, AudioObjectPropertySelector key, const char* label) {
    CFStringRef string = nullptr;
    char text[1024]{};
    if (get(id,address(key),string) && string) {
        if (CFStringGetCString(string,text,sizeof(text),kCFStringEncodingUTF8))
            std::fprintf(stderr,"%s=%s\n",label,text);
        CFRelease(string);
    }
}
struct Row {
    AudioTimeStamp now{}, input{}, output{};
    uint64_t entry{}, before{}, after{}, end{}, cpuStart{}, cpuEnd{};
    UInt32 frames{};
};
struct Trial {
    explicit Trial(bool enabled): rows(capacity), enabled(enabled) {
        for (size_t i=0;i<tone.size();++i) tone[i]=.4*std::sin(2*3.141592653589793*220*i/rate);
        detector.prepare(rate,32);
    }
    std::vector<Row> rows;
    std::array<double,rate+block> tone{};
    premix::Nacf detector;
    size_t count{}, offset{}, emitted{};
    double sum{};
    bool bad{}, enabled;
};
uint64_t cpuNs() noexcept {
    timespec t{};
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t)) return UINT64_MAX;
    return static_cast<uint64_t>(t.tv_sec)*1000000000ULL+t.tv_nsec;
}
OSStatus render(AudioDeviceID, const AudioTimeStamp* now,const AudioBufferList*,
    const AudioTimeStamp* input,AudioBufferList* buffers,const AudioTimeStamp* out,void* context) {
    const auto entry=mach_absolute_time();
    auto& trial=*static_cast<Trial*>(context);
    UInt32 frames=0;
    if (buffers) for (UInt32 i=0;i<buffers->mNumberBuffers;++i) {
        auto& buf=buffers->mBuffers[i];
        if (!buf.mData) continue;
        std::memset(buf.mData,0,buf.mDataByteSize);
        const auto stride=sizeof(Float32)*buf.mNumberChannels;
        if (!stride || buf.mDataByteSize % stride || buf.mDataByteSize/stride!=block)
            trial.bad=true;
        else frames=block;
    }
    if (!now || !out || frames!=block || trial.count==capacity) { trial.bad=true; return noErr; }
    auto& row=trial.rows[trial.count++];
    row.now=*now; row.output=*out; if(input) row.input=*input;
    row.entry=entry; row.frames=frames;
    row.cpuStart=cpuNs();
    row.before=mach_absolute_time();
    if (trial.enabled) {
        trial.detector.processBlock(trial.tone.data()+trial.offset,frames,[&](const premix::NacfFrame& f){
            ++trial.emitted; trial.sum+=f.hz;
        });
    }
    row.after=mach_absolute_time();
    row.cpuEnd=cpuNs();
    trial.offset=(trial.offset+frames)%rate;
    row.end=mach_absolute_time();
    return noErr;
}
bool config(AudioDeviceID id) {
    Float64 hz{}; UInt32 n{};
    return get(id,address(kAudioDevicePropertyNominalSampleRate),hz) &&
        get(id,address(kAudioDevicePropertyBufferFrameSize),n) && hz==rate && n==block;
}
bool arm(AudioDeviceID id,bool enabled,double nsPerTick) {
    Trial t(enabled);
    AudioDeviceIOProcID proc{};
    if (!config(id) || AudioDeviceCreateIOProcID(id,render,&t,&proc)!=noErr) return false;
    if (AudioDeviceStart(id,proc)!=noErr) { AudioDeviceDestroyIOProcID(id,proc); return false; }
    std::this_thread::sleep_for(5s);
    // Destroy before reading callback-owned storage. On teardown failure the
    // process must terminate before freeing callback context.
    if (AudioDeviceStop(id,proc)!=noErr || AudioDeviceDestroyIOProcID(id,proc)!=noErr) {
        std::fprintf(stderr,"HAL teardown failure; check device settings\n"); std::_Exit(2);
    }
    bool valid=!t.bad && config(id) && t.count>=2;
    size_t gaps=0, late=0, flagsMissing=0;
    double prevSample=0;
    uint64_t prevHost=0,prevEntry=0;
    std::vector<double> walls;
    auto delta=[&](uint64_t a,uint64_t b){return (a>=b?double(a-b):-double(b-a))*nsPerTick/1000.;};
    for(size_t i=0;i<t.count;++i) {
        const Row& r=t.rows[i];
        const bool present=(r.now.mFlags & kAudioTimeStampHostTimeValid) &&
            (r.output.mFlags & kAudioTimeStampHostTimeValid) &&
            (r.output.mFlags & kAudioTimeStampSampleTimeValid) && std::isfinite(r.output.mSampleTime);
        if(!present) ++flagsMissing;
        if(i && (r.output.mSampleTime-prevSample!=block || r.output.mHostTime<=prevHost)) ++gaps;
        if (r.cpuEnd==UINT64_MAX || r.cpuStart==UINT64_MAX || r.cpuEnd<r.cpuStart ||
            r.before<r.entry || r.after<r.before || r.end<r.after || (i && r.entry<=prevEntry)) valid=false;
        prevSample=r.output.mSampleTime; prevHost=r.output.mHostTime;
        const double wall=delta(r.after,r.before);
        walls.push_back(wall);
        const double margin=delta(r.output.mHostTime,r.end);
        if(present && margin<0) ++late;
        std::printf("%d,%zu,%u,%u,%.2f,%llu,%u,%.2f,%llu,%u,%.2f,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%.3f,%.3f,%.3f,%.3f,%.3f\n",
            int(enabled),i,unsigned(r.frames),unsigned(r.now.mFlags),r.now.mSampleTime,(unsigned long long)r.now.mHostTime,
            unsigned(r.input.mFlags),r.input.mSampleTime,(unsigned long long)r.input.mHostTime,
            unsigned(r.output.mFlags),r.output.mSampleTime,(unsigned long long)r.output.mHostTime,
            (unsigned long long)r.entry,(unsigned long long)r.before,(unsigned long long)r.after,
            (unsigned long long)r.end,(unsigned long long)r.cpuStart,(unsigned long long)r.cpuEnd,
            wall,(double(r.cpuEnd)-double(r.cpuStart))/1000.,delta(r.entry,r.now.mHostTime),
            i?delta(r.entry,prevEntry)-1.e6*block/rate:0.,margin);
        prevEntry=r.entry;
    }
    std::sort(walls.begin(),walls.end());
    const double p99=walls.empty()?0.:walls[size_t(std::ceil(.99*walls.size()))-1];
    const double seconds=t.count<2?0:delta(prevEntry,t.rows[0].entry)/1.e6;
    const size_t samples=t.count*block;
    const size_t expected=samples<1411?0:1+(samples-1411)/441;
    valid=valid && !flagsMissing && !gaps && seconds>=4.5 &&
        (enabled ? expected>0 && t.emitted==expected && t.sum>0 : t.emitted==0);
    std::fprintf(stderr,"arm=%d frames_per_callback=%u callbacks=%zu duration_s=%.3f emitted=%zu gaps=%zu missing_flags=%zu process_p99_us=%.3f late_presentation=%zu instrument_valid=%d\n",
        int(enabled),block,t.count,seconds,t.emitted,gaps,flagsMissing,p99,late,int(valid));
    return valid && !std::ferror(stdout);
}
} // namespace
int main() {
    AudioDeviceID id{};
    if(!get(kAudioObjectSystemObject,address(kAudioHardwarePropertyDefaultOutputDevice),id) || !id) {
        std::fprintf(stderr,"No default HAL output device\n");return 3;
    }
    deviceString(id,kAudioObjectPropertyName,"device");
    deviceString(id,kAudioDevicePropertyDeviceUID,"uid");
    const auto sr=address(kAudioDevicePropertyNominalSampleRate);
    const auto bs=address(kAudioDevicePropertyBufferFrameSize);
    Float64 oldRate{}; UInt32 oldBlock{};
    if(!get(id,sr,oldRate) || !get(id,bs,oldBlock)) return 3;
    std::fprintf(stderr,"id=%u initial_rate=%.2f initial_block=%u\n",unsigned(id),oldRate,unsigned(oldBlock));
    int rc=3;
    if(request(id,sr,double(rate)) && request(id,bs,block) && config(id)) {
        AudioStreamBasicDescription format{};
        mach_timebase_info_data_t base{};
        if(get(id,address(kAudioDevicePropertyStreamFormat,kAudioDevicePropertyScopeOutput),format) &&
            format.mFormatID==kAudioFormatLinearPCM && (format.mFormatFlags & kAudioFormatFlagIsFloat) &&
            format.mBitsPerChannel==32 && format.mSampleRate==rate && mach_timebase_info(&base)==KERN_SUCCESS && base.denom) {
            double ns=double(base.numer)/base.denom;
            std::fprintf(stderr,"negotiated_rate=%u negotiated_block=%u host_tick_ns=%.12g\n",rate,block,ns);
            std::puts("detector,index,frames,now_flags,now_sample,now_host,input_flags,input_sample,input_host,out_flags,out_sample,out_host,entry,before_process,after_process,callback_end,cpu_start_ns,cpu_end_ns,process_wall_us,process_cpu_bracket_us,dispatch_from_inNow_us,entry_interval_error_us,presentation_margin_us");
            bool a=arm(id,false,ns);
            bool b=arm(id,true,ns);
            rc=a && b && std::fflush(stdout)==0?0:2;
        }
    }
    const bool restoredRate=request(id,sr,oldRate);
    const bool restoredBlock=request(id,bs,oldBlock);
    if (!restoredRate || !restoredBlock) {std::fprintf(stderr,"Device restoration failed\n");return 2;}
    if (rc==3) std::fprintf(stderr,"Device does not offer verified 44100 Hz / 64 frames / Float32 output\n");
    return rc;
}
