# Configuration

Mint Vision has no credentials or user-specific configuration. `capture_screen` accepts `target` (`virtual_desktop`, `monitor`, or `active_window`), an optional one-based `monitor_index`, and optional `max_dimension`. `check_screen_change` accepts the same target selection and an optional normalized difference threshold. There is no background capture setting: both tools sample the screen only when explicitly called.
