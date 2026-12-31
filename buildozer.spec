[app]
title = Chess
package.name = chesslan
package.domain = org.ali
source.dir = .
source.include_exts = py
version = 1.0
requirements = python3,kivy,arabic-reshaper,python-bidi==0.4.2,six
orientation = portrait
android.permissions = INTERNET,ACCESS_NETWORK_STATE,ACCESS_WIFI_STATE
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
