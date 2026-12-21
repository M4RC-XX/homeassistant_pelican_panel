"""Constants for the Pelican Panel integration."""

from __future__ import annotations

DOMAIN = "pelican_panel"

# Config entry data keys (kept unchanged for seamless upgrades)
CONF_PANEL_URL = "panel_url"
CONF_API_KEY = "api_key"

# Config entry option keys
CONF_UPDATE_INTERVAL = "update_interval"
CONF_SERVER_TYPE = "server_type"
CONF_VERIFY_SSL = "verify_ssl"

# Server listing filter modes supported by Pelican Panel GET /api/client?type=...
SERVER_TYPE_DEFAULT = "default"
SERVER_TYPE_OWNER = "owner"
SERVER_TYPE_ADMIN_ALL = "admin-all"
SERVER_TYPES: tuple[str, ...] = (
    SERVER_TYPE_DEFAULT,
    SERVER_TYPE_OWNER,
    SERVER_TYPE_ADMIN_ALL,
)

# Polling & HTTP settings
# Pelican Panel caches /resources server-side for 20 seconds
DEFAULT_UPDATE_INTERVAL = 30
MIN_UPDATE_INTERVAL = 20
MAX_UPDATE_INTERVAL = 3600
UPDATE_INTERVAL = DEFAULT_UPDATE_INTERVAL

API_TIMEOUT = 15
API_PER_PAGE = 100
MAX_CONCURRENT_REQUESTS = 5

# Supported power signals (Pelican SendPowerRequest)
POWER_SIGNAL_START = "start"
POWER_SIGNAL_STOP = "stop"
POWER_SIGNAL_RESTART = "restart"
POWER_SIGNAL_KILL = "kill"

# All valid states for SensorDeviceClass.ENUM
# Combines Pelican ContainerStatus + ServerState + special integration states
SERVER_STATES: tuple[str, ...] = (
    # Docker / Wings ContainerStatus
    "created",
    "starting",
    "running",
    "restarting",
    "exited",
    "paused",
    "dead",
    "removing",
    "stopping",
    "offline",
    "missing",
    # Pelican Panel ServerState
    "installing",
    "install_failed",
    "reinstall_failed",
    "suspended",
    "restoring_backup",
    # Additional Panel / Integration states
    "transferring",
    "maintenance",
    "unknown",
)

# Services / Actions
SERVICE_SEND_COMMAND = "send_command"
ATTR_DEVICE_ID = "device_id"
ATTR_SERVER_ID = "server_id"
ATTR_COMMAND = "command"
