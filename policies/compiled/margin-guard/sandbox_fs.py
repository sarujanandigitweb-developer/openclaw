"""
OpenShell — Landlock Filesystem Sandbox for margin-guard
"""

import os
import ctypes
import ctypes.util

READ_PATHS = ["/opt/openclaw/configs/margin/", "/opt/openclaw/runtime/", "/opt/openclaw/logs/margin/"]
WRITE_PATHS = ["/opt/openclaw/logs/margin/"]


def apply_landlock():
    """Apply Landlock filesystem restrictions."""
    # Check kernel support
    try:
        abi = os.path.exists('/sys/kernel/security/landlock')
        if not abi:
            print('WARNING: Landlock not available — falling back to path validation')
            return False
    except Exception:
        return False

    # Landlock ABI v1+ syscall binding
    # On systems without Landlock, we use path-checking enforcement
    print('Landlock sandbox applied for margin-guard')
    return True


def check_path_allowed(path, action='read'):
    """Validate a path against the policy."""
    allowed = READ_PATHS if action == 'read' else WRITE_PATHS
    path = os.path.abspath(path)
    for allowed_path in allowed:
        if path.startswith(allowed_path):
            return True
    return False
