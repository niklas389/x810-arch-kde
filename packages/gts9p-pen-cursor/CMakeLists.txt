# SPDX-License-Identifier: GPL-2.0-or-later
cmake_minimum_required(VERSION 3.20)
project(gts9p-pen-cursor LANGUAGES CXX)

set(QT_MAJOR_VERSION 6)    # ECM asks Qt 5 for its paths otherwise
find_package(ECM REQUIRED NO_MODULE)
list(APPEND CMAKE_MODULE_PATH ${ECM_MODULE_PATH})
include(KDEInstallDirs)
include(KDECMakeSettings)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# KWin's package names these in its link interface without finding them all.
find_package(Qt6 REQUIRED COMPONENTS Core Gui Widgets DBus Quick)
find_package(KF6 REQUIRED COMPONENTS Config CoreAddons WindowSystem)
find_package(KWin REQUIRED)

# kcoreaddons_add_plugin wants to know where the build puts libraries.
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/bin)

# The file's name is the effect's id.
kcoreaddons_add_plugin(gts9p_pen_circle SOURCES pencircle.cpp INSTALL_NAMESPACE "kwin/effects/plugins")
target_link_libraries(gts9p_pen_circle PRIVATE KWin::kwin KF6::ConfigCore Qt6::Gui)
