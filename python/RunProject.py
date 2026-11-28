# -*- coding: utf-8 -*-

from __future__ import print_function

import os
import shutil
import sys
import time

import win32com.client

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, "Config", "VehiclePlatform.cfg")
REPORT_DIR = os.path.join(ROOT, "Tests", "Reports")

# Must be the "Test report path" of the test module (Test Report tab)
REPORT_FILE = os.path.join(REPORT_DIR, "TestReport.vtestreport")

STARTUP_WAIT = 3       # seconds after measurement start (FlexRay / Ethernet startup)
TEST_TIMEOUT = 120     # seconds to wait for the tests to finish


def wait_for(condition, timeout, what):
    start = time.time()
    while not condition():
        if time.time() - start > timeout:
            raise RuntimeError("Timeout while waiting for " + what)
        time.sleep(0.5)


def members(obj):
    """Names of the COM properties and methods of an object (for --discover)."""
    names = set()
    for attr in ("_prop_map_get_", "_prop_map_put_"):
        names.update(getattr(obj, attr, {}).keys())
    names.update(getattr(obj, "_dispid_to_func_", {}).values())
    return sorted(names)


def discover(canoe):
    setup = canoe.Configuration.TestSetup
    print("TestSetup        :", members(setup))
    envs = setup.TestEnvironments
    print("TestEnvironments :", members(envs))
    try:
        print("  Count = %s" % envs.Count)
    except Exception as error:
        print("  Count failed: %s" % error)
    for index in (0, 1):
        try:
            env = envs.Item(index)
            print("  Item(%d) works, members: %s" % (index, members(env)))
        except Exception as error:
            print("  Item(%d) failed: %s" % (index, error))


def get_environment(canoe):
    """First test environment of the test setup (index 1, then 0 as a fallback)."""
    envs = canoe.Configuration.TestSetup.TestEnvironments
    try:
        print("    test environments found: %s" % envs.Count)
    except Exception:
        pass
    for index in (1, 0):
        try:
            return envs.Item(index)
        except Exception:
            pass
    raise RuntimeError("no test environment found - run: python RunProject.py --discover")


def open_config(canoe):
    """Open the configuration. A running measurement, a configuration that is
    already loaded, or a dialog box in CANoe can make Open fail."""
    if canoe.Measurement.Running:
        print("    a measurement is running - stopping it first")
        canoe.Measurement.Stop()
        wait_for(lambda: not canoe.Measurement.Running, 30, "the measurement to stop")

    loaded = ""
    try:
        loaded = canoe.Configuration.FullName
        print("    already loaded in CANoe: %s" % loaded)
    except Exception:
        print("    no configuration loaded yet")

    try:
        canoe.Open(CONFIG, False, False)
    except Exception as error:
        same = os.path.normcase(os.path.abspath(loaded)) == os.path.normcase(CONFIG)
        if loaded and same:
            print("    Open failed (%s), but this configuration is already loaded - continuing" % error)
        else:
            raise


def run_tests(canoe):
    """Execute all test modules of the first test environment."""
    env = get_environment(canoe)

    # the report is written when the tests finish, so an old file must not count
    if os.path.exists(REPORT_FILE):
        os.remove(REPORT_FILE)

    # the name of the "execute all test modules" method differs between versions
    started = False
    for name in ("ExecuteAll", "Execute", "Start"):
        method = getattr(env, name, None)
        if method is not None:
            print("    calling %s()" % name)
            method()
            started = True
            break
    if not started:
        print("    members of the test environment: %s" % members(env))
        raise RuntimeError("no method found to execute the test environment")

    wait_for(lambda: os.path.exists(REPORT_FILE), TEST_TIMEOUT, "the test report")
    time.sleep(2)  # let CANoe finish writing the file


def save_report():
    """Keep a time-stamped copy next to the report."""
    stamp = time.strftime("%Y%m%d_%H%M%S")
    copy = os.path.join(REPORT_DIR, "TestReport_%s.vtestreport" % stamp)
    shutil.copyfile(REPORT_FILE, copy)
    return copy


def main():
    if not os.path.exists(CONFIG):
        print("Configuration not found: %s" % CONFIG)
        return 1
    if not os.path.isdir(REPORT_DIR):
        os.makedirs(REPORT_DIR)

    print("NOTE: save your work and close CANoe first - this script closes CANoe at the end.")
    print("1/8 Opening CANoe ...")
    try:
        canoe = win32com.client.gencache.EnsureDispatch("CANoe.Application")
    except Exception:
        canoe = win32com.client.Dispatch("CANoe.Application")
    canoe.Visible = True

    result = 0
    try:
        print("2/8 Loading %s" % CONFIG)
        open_config(canoe)

        if "--discover" in sys.argv:
            discover(canoe)
            return 0

        print("3/8 Starting measurement ...")
        canoe.Measurement.Start()
        wait_for(lambda: canoe.Measurement.Running, 30,
                 "the measurement to start (look for compile errors in the CANoe Write window)")
        time.sleep(STARTUP_WAIT)

        print("4/8 Executing test modules ...")
        run_tests(canoe)

        print("5/8 Report generated: %s" % REPORT_FILE)
        print("6/8 Saving report ...")
        print("    saved copy: %s" % save_report())

    except Exception as error:
        print("ERROR: %s" % error)
        result = 1

    finally:
        print("7/8 Stopping measurement ...")
        try:
            if canoe.Measurement.Running:
                canoe.Measurement.Stop()
                wait_for(lambda: not canoe.Measurement.Running, 30, "the measurement to stop")
        except Exception as error:
            print("    could not stop the measurement: %s" % error)

        print("8/8 Closing CANoe ...")
        try:
            canoe.Quit()
        except Exception as error:
            print("    could not close CANoe: %s" % error)

    return result


if __name__ == "__main__":
    sys.exit(main())