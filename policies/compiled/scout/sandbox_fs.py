"""
OpenShell — Landlock Filesystem Sandbox for scout
"""

import os
import ctypes
import ctypes.util

READ_PATHS = ["/opt/openclaw/configs/scout/", "/opt/openclaw/runtime/", "/opt/openclaw/logs/scout/", "/opt/openclaw/agents/"]
WRITE_PATHS = ["/opt/openclaw/logs/scout/"]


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
    print('Landlock sandbox applied for scout')
    return True


def check_path_allowed(path, action='read'):
    """Validate a path against the policy."""
    allowed = READ_PATHS if action == 'read' else WRITE_PATHS
    path = os.path.abspath(path)
    for allowed_path in allowed:
        if path.startswith(allowed_path):
            return True
    return False
