#pragma once

#define PLUG_NAME "PITCH"
#define PLUG_MFR "PRE-MIX TOOLS"
#define PLUG_VERSION_HEX 0x00000200
#define PLUG_VERSION_STR "0.2.0"
#define PLUG_UNIQUE_ID 'Ptch'
#define PLUG_MFR_ID 'Pmxt'
#define PLUG_URL_STR ""
#define PLUG_EMAIL_STR ""
#define PLUG_COPYRIGHT_STR ""
#define PLUG_CLASS_NAME PitchPlugin

#define BUNDLE_NAME "PITCH"
#define BUNDLE_MFR "premixtools"
#define BUNDLE_DOMAIN "com"

#define PLUG_CHANNEL_IO "1-1 2-2"
#define PLUG_LATENCY 0
#define PLUG_TYPE 0
#define PLUG_DOES_MIDI_IN 0
#define PLUG_DOES_MIDI_OUT 0
#define PLUG_DOES_MPE 0
#define PLUG_DOES_STATE_CHUNKS 0
#define PLUG_HAS_UI 1
#define PLUG_HOST_RESIZE 0
#define PLUG_WIDTH 500
#define PLUG_HEIGHT 300
#define PLUG_FPS 60
#define PLUG_SHARED_RESOURCES 0
#define SHARED_RESOURCES_SUBPATH "PITCH"

#define AUV2_ENTRY PitchPlugin_Entry
#define AUV2_ENTRY_STR "PitchPlugin_Entry"
#define AUV2_FACTORY PitchPlugin_Factory
#define AUV2_VIEW_CLASS PitchPlugin_View
#define AUV2_VIEW_CLASS_STR "PitchPlugin_View"

#define VST3_SUBCATEGORY "Fx"

