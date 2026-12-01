"""Keep objects from closed Tk test windows from being finalized by a later worker."""
import gc

import pytest


@pytest.fixture(autouse=True)
def finalize_closed_windows_on_test_thread():
    yield
    # The suite opens multiple Tcl interpreters in sequence. Collect any leftover
    # widget cycles on their owning thread, after the test and its fixtures exit.
    gc.collect()
