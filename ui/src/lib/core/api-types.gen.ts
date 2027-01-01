// Generated from docs/openapi.json by `npm run api-types`; do not edit.
// The Python response models are the source: run `make api-schema` first.

export interface paths {
  '/api/v1/alarms': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Alarms
     * @description Return the journalled alarm transitions of a window as JSON or CSV.
     */
    get: operations['alarms_api_v1_alarms_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/archive': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Archive Status
     * @description ``GET archive``: whether the archive runs, the stored months, years and seasons.
     */
    get: operations['archive_status_api_v1_archive_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/archive/delete': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Delete Archive
     * @description ``POST archive/delete``: delete a frozen month or every frozen month of a year.
     */
    post: operations['delete_archive_api_v1_archive_delete_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/archive/months/{month}': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Download Month
     * @description ``GET archive/months/{month}``: one month's zip (the open month as it stands).
     */
    get: operations['download_month_api_v1_archive_months__month__get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/archive/seasons/{season}': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Download Season
     * @description ``GET archive/seasons/{season}``: the frozen months of a heating season (Aug-Jul).
     */
    get: operations['download_season_api_v1_archive_seasons__season__get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/archive/years/{year}': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Download Year
     * @description ``GET archive/years/{year}``: the frozen months of a calendar year and a manifest.
     */
    get: operations['download_year_api_v1_archive_years__year__get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/audit': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Audit Events
     * @description ``GET audit``: audit events (JSON or CSV).
     */
    get: operations['audit_events_api_v1_audit_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/auth/keys': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * List Keys
     * @description List the API keys (newest first, no secrets) and the environment tokens.
     */
    get: operations['list_keys_api_v1_auth_keys_get'];
    put?: never;
    /**
     * Create Key
     * @description Make an API key and return its secret, which is never shown again.
     */
    post: operations['create_key_api_v1_auth_keys_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/auth/keys/{key_id}': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    post?: never;
    /**
     * Revoke Key
     * @description Revoke an API key at once and close what it holds open; the row is kept.
     */
    delete: operations['revoke_key_api_v1_auth_keys__key_id__delete'];
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/auth/me': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Auth Me
     * @description Return the role of the caller, how it was granted and whether authentication is on.
     */
    get: operations['auth_me_api_v1_auth_me_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/commands': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Commands
     * @description Return the journalled command events of a window as JSON or CSV.
     */
    get: operations['commands_api_v1_commands_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Current
     * @description Return the effective configuration document.
     */
    get: operations['current_api_v1_config_get'];
    /**
     * Apply
     * @description Apply changes as a new configuration version.
     */
    put: operations['apply_api_v1_config_put'];
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/export': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Export
     * @description Return the configuration document as a download, secrets left out.
     */
    get: operations['export_api_v1_config_export_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/ha': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    /**
     * Ha Connection
     * @description Store the Home Assistant URL and token.
     */
    put: operations['ha_connection_api_v1_config_ha_put'];
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/ha/test': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Ha Test
     * @description Test a Home Assistant connection and its signals.
     */
    post: operations['ha_test_api_v1_config_ha_test_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/mqtt': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Mqtt Status
     * @description Return the state of the MQTT ingest connection.
     */
    get: operations['mqtt_status_api_v1_config_mqtt_get'];
    /**
     * Mqtt Connection
     * @description Store and apply the MQTT broker connection.
     */
    put: operations['mqtt_connection_api_v1_config_mqtt_put'];
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/mqtt/test': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Mqtt Test
     * @description Test an MQTT broker connection without storing it.
     */
    post: operations['mqtt_test_api_v1_config_mqtt_test_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/notify': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    /**
     * Notify Connection
     * @description Store the notification channels (Telegram, HA, ntfy) and the dead-man ping.
     */
    put: operations['notify_connection_api_v1_config_notify_put'];
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/preview': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Preview
     * @description Validate proposed changes and replay recent decisions with them.
     */
    post: operations['preview_api_v1_config_preview_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/reset-ack': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Reset Ack
     * @description Acknowledge a lost or reset stored configuration.
     */
    post: operations['reset_ack_api_v1_config_reset_ack_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/rollback': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Rollback
     * @description Apply an older version's document as a new version.
     */
    post: operations['rollback_api_v1_config_rollback_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/schema': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Schema
     * @description Return the configuration schema with the effective limits.
     */
    get: operations['schema_api_v1_config_schema_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/signals': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Signal Candidates
     * @description Return the signals the configuration can pick from.
     */
    get: operations['signal_candidates_api_v1_config_signals_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/validate': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Validate
     * @description Validate proposed changes without applying them.
     */
    post: operations['validate_api_v1_config_validate_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/versions': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Versions
     * @description Return the newest configuration versions.
     */
    get: operations['versions_api_v1_config_versions_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/config/versions/{number}': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Version
     * @description Return one configuration version with its values.
     */
    get: operations['version_api_v1_config_versions__number__get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/away': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Away Get
     * @description ``GET control/away``: the away period, if any, and its settings.
     */
    get: operations['away_get_api_v1_control_away_get'];
    /**
     * Away Put
     * @description ``PUT control/away``: set an away period until a time.
     */
    put: operations['away_put_api_v1_control_away_put'];
    post?: never;
    /**
     * Away Delete
     * @description ``DELETE control/away``: end the away period now (comfort applies again).
     */
    delete: operations['away_delete_api_v1_control_away_delete'];
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/boost': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Boost Get
     * @description ``GET control/boost``: the boost in force, if any, and its settings.
     */
    get: operations['boost_get_api_v1_control_boost_get'];
    put?: never;
    /**
     * Boost Post
     * @description ``POST control/boost``: raise (or lower) the room target for a while.
     */
    post: operations['boost_post_api_v1_control_boost_post'];
    /**
     * Boost Delete
     * @description ``DELETE control/boost``: end the boost now.
     */
    delete: operations['boost_delete_api_v1_control_boost_delete'];
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/dayshift': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Dayshift
     * @description ``GET control/dayshift``: the sun day shift's mode, phase, offset, reasons and guards.
     */
    get: operations['dayshift_api_v1_control_dayshift_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/features': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Features
     * @description ``GET control/features``: every switchable feature with its state.
     */
    get: operations['features_api_v1_control_features_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/house-curve/approve': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Approve
     * @description ``POST control/house-curve/approve``: approve the pending candidate (compare-and-set).
     */
    post: operations['approve_api_v1_control_house_curve_approve_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/house-curve/refit': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Refit
     * @description ``POST control/house-curve/refit``: start a learner run that stores a candidate.
     */
    post: operations['refit_api_v1_control_house_curve_refit_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/house-curve/rollback': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Rollback
     * @description ``POST control/house-curve/rollback``: back to the previously approved parameters.
     */
    post: operations['rollback_api_v1_control_house_curve_rollback_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/pause': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Pause
     * @description ``POST control/pause``: pause control (nothing is sent until resumed).
     */
    post: operations['pause_api_v1_control_pause_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/release': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Release Status
     * @description ``GET control/release``: the last release and rehearsals.
     */
    get: operations['release_status_api_v1_control_release_get'];
    put?: never;
    /**
     * Release
     * @description ``POST control/release``: hand control back to the pump (or rehearse it).
     */
    post: operations['release_api_v1_control_release_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/release-hold': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Release Hold
     * @description ``POST control/release-hold``: release a foreign-writer or verification hold.
     */
    post: operations['release_hold_api_v1_control_release_hold_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/resume': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Resume
     * @description ``POST control/resume``: switch control on again (ends the pause).
     */
    post: operations['resume_api_v1_control_resume_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/schedule/preview': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Schedule Preview Get
     * @description ``GET control/schedule/preview?days=7``: the time schedule's changes of the coming days.
     */
    get: operations['schedule_preview_get_api_v1_control_schedule_preview_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/snapshot': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Snapshot
     * @description ``GET control/snapshot``: the go-live snapshot and whether one can be captured.
     */
    get: operations['snapshot_api_v1_control_snapshot_get'];
    put?: never;
    /**
     * Capture
     * @description ``POST control/snapshot``: capture the pump's settings by hand.
     */
    post: operations['capture_api_v1_control_snapshot_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/control/stove': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Stove
     * @description ``POST control/stove``: switch wood-stove mode on or off.
     */
    post: operations['stove_api_v1_control_stove_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/decisions': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Decisions
     * @description Return the journalled control decisions of a window as JSON or CSV.
     */
    get: operations['decisions_api_v1_decisions_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/decisions/latest': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Decisions Latest
     * @description Return the latest control decision and the control status.
     */
    get: operations['decisions_latest_api_v1_decisions_latest_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/decisions/series': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Decision Series
     * @description ``GET decisions/series``: the controller's decisions over time.
     */
    get: operations['decision_series_api_v1_decisions_series_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/diagnostics': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Diagnostics
     * @description ``GET diagnostics``: the redacted diagnostics bundle as a download.
     */
    get: operations['diagnostics_api_v1_diagnostics_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/export/archive': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Export Archive
     * @description ``GET export/archive``: a fresh copy of ``history.db``, the configuration and a manifest.
     */
    get: operations['export_archive_api_v1_export_archive_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/export/capture': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Export Capture
     * @description ``GET export/capture``: the stored changes as capture-format JSONL, streamed.
     */
    get: operations['export_capture_api_v1_export_capture_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/export/journal/{kind}': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Export Journal
     * @description ``GET export/journal/{kind}``: decisions, commands, alarms or forecasts, streamed.
     */
    get: operations['export_journal_api_v1_export_journal__kind__get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/export/series': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Export Series
     * @description ``GET export/series``: signal history as a streamed CSV or NDJSON download.
     */
    get: operations['export_series_api_v1_export_series_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/health': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Health
     * @description Return the service health.
     */
    get: operations['health_api_v1_health_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/history': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * History
     * @description Return the history of the requested signals as JSON or CSV.
     */
    get: operations['history_api_v1_history_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/history/compact': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * History Compact
     * @description ``POST history/compact``: compact ``history.db`` now (the writer pauses meanwhile).
     */
    post: operations['history_compact_api_v1_history_compact_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/history/signals': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * History Signals
     * @description ``GET history/signals``: every signal with stored history and its range per resolution.
     */
    get: operations['history_signals_api_v1_history_signals_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/history/storage': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * History Storage
     * @description ``GET history/storage``: database size per table and resolution, and the projection.
     */
    get: operations['history_storage_api_v1_history_storage_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/insight/basics': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Basics
     * @description ``GET insight/basics``: heat loss and heat from the heat pump.
     */
    get: operations['basics_api_v1_insight_basics_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/insight/daily': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Daily
     * @description ``GET insight/daily``: the last ``days`` local days.
     */
    get: operations['daily_api_v1_insight_daily_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/insight/house-curve': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * House Curve Get
     * @description ``GET insight/house-curve``: the learned house curve, its parts and the candidates.
     *
     *     Never runs the learner (the component and a refit do).
     */
    get: operations['house_curve_get_api_v1_insight_house_curve_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/insight/house-curve/forecast': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Forecast Get
     * @description ``GET insight/house-curve/forecast``: the house curve hour by hour (24 h back, then ahead).
     */
    get: operations['forecast_get_api_v1_insight_house_curve_forecast_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/insight/periods': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Periods
     * @description ``GET insight/periods``: energy, COP and degree days per month, year or season.
     */
    get: operations['periods_api_v1_insight_periods_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/insight/runs': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Runs
     * @description ``GET insight/runs``: compressor runs per local day.
     */
    get: operations['runs_api_v1_insight_runs_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/live/ticket': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Live Ticket
     * @description Issue a short-lived ticket for opening the WebSocket.
     */
    post: operations['live_ticket_api_v1_live_ticket_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/notifications/status': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Notifications
     * @description ``GET notifications/status``: what is configured, sent and failing (no secrets).
     */
    get: operations['notifications_api_v1_notifications_status_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/notifications/test': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Notifications Test
     * @description ``POST notifications/test``: send a test notification or dead-man ping at once.
     */
    post: operations['notifications_test_api_v1_notifications_test_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/openapi.json': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Openapi Document
     * @description ``GET openapi.json``: the API v1 contract, the document ``docs/openapi.json`` holds.
     *
     *     Built once per process in a worker thread from a scratch app with default settings,
     *     so it is the same for every installation. The contract module builds this app, so
     *     it is imported here, at the first request, not when the router module loads.
     */
    get: operations['openapi_document_api_v1_openapi_json_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/pump/actions/{action_id}': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Act
     * @description Trigger a one-shot pump action (pro mode, ``confirm`` required), or say why not.
     */
    post: operations['act_api_v1_pump_actions__action_id__post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/pump/settings': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Read
     * @description Return the pump settings payload.
     */
    get: operations['read_api_v1_pump_settings_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/pump/settings/{setting_id}': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Write
     * @description Write one pump setting as an operator, or answer why it was refused.
     */
    post: operations['write_api_v1_pump_settings__setting_id__post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/replay': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Start Replay
     * @description ``POST replay``: start a replay of a period with the chosen configuration.
     */
    post: operations['start_replay_api_v1_replay_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/replay/{job_id}': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Replay Job
     * @description ``GET replay/{id}``: a replay's phase and progress, and its result when done.
     */
    get: operations['replay_job_api_v1_replay__job_id__get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/replay/{job_id}/cancel': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Cancel Replay
     * @description ``POST replay/{id}/cancel``: stop a running replay.
     */
    post: operations['cancel_replay_api_v1_replay__job_id__cancel_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/replay/coverage': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Coverage
     * @description ``GET replay/coverage``: where stored decisions exist, per day and version.
     *
     *     The history database is read in a worker thread, never on the event loop.
     */
    get: operations['coverage_api_v1_replay_coverage_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/shadow/divergence': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Divergence
     * @description ``GET shadow/divergence``: ovenbird against the pump's setpoint, with episodes.
     */
    get: operations['divergence_api_v1_shadow_divergence_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/shadow/episodes/explain': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Explain
     * @description ``POST shadow/episodes/explain``: mark (or unmark) an episode as explained.
     */
    post: operations['explain_api_v1_shadow_episodes_explain_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/snapshot': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Snapshot
     * @description Return the latest value of the signals; ``all=true`` adds the record-only ones.
     */
    get: operations['snapshot_api_v1_snapshot_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/system/about': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * About
     * @description ``GET system/about``: version, uptime, connections and the control state.
     */
    get: operations['about_api_v1_system_about_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/system/access': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Access
     * @description ``GET system/access``: the login, the tokens, the publish gates and the API paths.
     *
     *     Read-only: every value is set in the environment, and each part names its
     *     variables. No secret is returned; the admin user name only to an admin.
     */
    get: operations['access_api_v1_system_access_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/system/heishamon': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Heishamon
     * @description ``GET system/heishamon``: the board's health and the pump's lifetime counters.
     */
    get: operations['heishamon_api_v1_system_heishamon_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/system/heishamon/settings': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Board Settings
     * @description ``GET system/heishamon/settings``: the board's own options (admin).
     */
    get: operations['board_settings_api_v1_system_heishamon_settings_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/trial/envelope-proof': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /**
     * Envelope Proof
     * @description ``POST trial/envelope-proof``: confirm or clear the recorded envelope rule corrections.
     */
    post: operations['envelope_proof_api_v1_trial_envelope_proof_post'];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/trial/status': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Trial Status
     * @description ``GET trial/status``: the go-live checklist and the trial summary.
     */
    get: operations['trial_status_api_v1_trial_status_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  '/api/v1/weather': {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /**
     * Read
     * @description Return the measured, forecast and filtered outside temperature around now.
     */
    get: operations['read_api_v1_weather_get'];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
}
export type webhooks = Record<string, never>;
export interface components {
  schemas: {
    /** @description The control loop's mode, ticks and state. */
    AboutControl: {
      configured_mode: components['schemas']['ModeName'];
      interval_s: number;
      last_tick_at: string | null;
      mode: components['schemas']['ModeName'];
      paused: boolean;
      publishing: boolean;
      releasing: boolean;
      restored_state: boolean;
      ticks: number;
    };
    /** @description Where the API lives, relative to the page (it also works behind a path prefix). */
    AccessApi: {
      base_path: string;
      openapi_path: string;
      ticket_path: string;
      version: number;
      websocket_path: string;
    };
    /** @description The role of the caller and how it was granted, as in ``auth/me``. */
    AccessCaller: {
      role: components['schemas']['RoleName'];
      via: components['schemas']['ViaName'];
    };
    /** @description The bearer tokens set in the environment: only whether each is set. */
    AccessEnvTokens: {
      env: components['schemas']['EnvTokensEnv'];
      operate: components['schemas']['SetName'];
      read: components['schemas']['SetName'];
    };
    /**
     * @description The conditions without which no command reaches the pump.
     *
     *     ``control_mode`` is the installation's mode (the ceiling) and ``effective_mode`` the
     *     one the loop runs in (``shadow`` while paused); ``broker_listed`` is whether the
     *     connected broker is one of ``command_brokers``; ``publishing`` is whether commands
     *     may be published now, and ``refusals`` says why not.
     */
    AccessGates: {
      allow_commands: boolean;
      broker_listed: boolean;
      command_brokers: string[];
      control_mode: components['schemas']['ModeName'];
      effective_mode: components['schemas']['ModeName'];
      env: components['schemas']['GatesEnv'];
      publishing: boolean;
      refusals: string[];
      simulation: boolean;
    };
    /**
     * @description How requests log in.
     *
     *     ``auth`` is ``off`` with ``OVENBIRD_AUTH=off`` (local clients are admin without a
     *     login); ``admin_configured`` is whether an admin exists (a password, ingress or
     *     authentication off); ``admin_username`` is only given to an admin caller.
     */
    AccessLogin: {
      admin_configured: boolean;
      admin_password: components['schemas']['SetName'];
      admin_username: string | null;
      /** @enum {string} */
      auth: 'on' | 'off';
      env: components['schemas']['LoginEnv'];
      ingress: boolean;
      trusted_proxies: string[];
    };
    /** @description The command adapter: holds, queue, verification, budget and counters. */
    AdapterStatus: {
      budget: components['schemas']['Budget'];
      corrections: components['schemas']['Corrections'];
      counters: {
        [key: string]: number;
      };
      hold: string | null;
      hold_incidents: number;
      hold_latched: boolean;
      hold_until: string | null;
      in_flight: components['schemas']['InFlight'] | null;
      queued: {
        [key: string]: number;
      };
      safety_hold: string[];
      setpoint_register: string;
      verified: {
        [key: string]: number | null;
      };
    };
    /** @description An active alarm. */
    Alarm: {
      code: string;
      detail: {
        [key: string]: unknown;
      };
      message: string;
      severity: components['schemas']['SeverityName'];
      since: string;
    };
    /** @description A journalled alarm or hold transition. */
    AlarmEvent: {
      at: string;
      code: string;
      detail: {
        [key: string]: unknown;
      };
      event: components['schemas']['AlarmEventName'];
      message: string;
      severity: components['schemas']['SeverityName'];
    };
    /** @enum {string} */
    AlarmEventName: 'raised' | 'cleared' | 'started' | 'expired' | 'released' | 'recognised';
    /** @description ``GET alarms``: the active alarms and the events in a window. */
    AlarmsPage: {
      active: components['schemas']['Alarm'][];
      events: components['schemas']['AlarmEvent'][];
      from: string;
      limit: number;
      to: string;
    };
    /** @description ``POST auth/keys``: the new key and its secret, shown this once. */
    ApiKeyCreated: {
      key: components['schemas']['ApiKeyEntry'];
      secret: string;
    };
    /** @description One API key as listed: who made it, when it was used, whether it still works. */
    ApiKeyEntry: {
      created_at: string;
      created_by: string;
      expires_at: string | null;
      id: string;
      last_used_at: string | null;
      last_used_from: string | null;
      name: string;
      prefix: string;
      purpose: components['schemas']['KeyPurposeName'];
      revoked_at: string | null;
      revoked_by: string | null;
      role: components['schemas']['KeyRoleName'];
      state: components['schemas']['KeyStateName'];
    };
    /** @description ``GET auth/keys``: the keys (newest first) and the environment tokens. */
    ApiKeyList: {
      active: number;
      environment: components['schemas']['EnvironmentToken'][];
      keys: components['schemas']['ApiKeyEntry'][];
      max_active: number;
    };
    /** @description ``DELETE auth/keys/{id}``: the revoked key. */
    ApiKeyRevoked: {
      key: components['schemas']['ApiKeyEntry'];
    };
    /** @description ``PUT config`` and ``POST config/rollback``: the new version and configuration. */
    ApplyResult: {
      /** @constant */
      applies: 'next_tick';
      config: components['schemas']['ConfigDoc'];
      version: number;
    };
    /** @description What the arbiter decided for one intent. */
    ArbiterEntry: {
      action: string;
      actual: number | null;
      intent: number | null;
      kind: string;
      reason: string;
    };
    /** @description ``POST archive/delete``: the months removed and the archive afterwards. */
    ArchiveDeleteResult: {
      archive: components['schemas']['ArchiveStatus'];
      deleted: string[];
    };
    /** @description A calendar year or heating season with stored months. */
    ArchiveGroup: {
      bytes: number;
      complete: boolean;
      first: string | null;
      id: string;
      kind: components['schemas']['ArchiveGroupKind'];
      last: string | null;
      months: string[];
      of: number;
      open_months: string[];
      period: string;
    };
    /** @enum {string} */
    ArchiveGroupKind: 'year' | 'season';
    /** @description One stored month: frozen (final) or open (being built). */
    ArchiveMonth: {
      archived_to: string | null;
      bytes: number;
      complete: boolean | null;
      created_at: string | null;
      days: number | null;
      days_total: number;
      decision_days: number | null;
      from: string | null;
      missing_days: number | null;
      period: string;
      state: components['schemas']['ArchiveMonthState'];
      to: string | null;
    };
    /** @enum {string} */
    ArchiveMonthState: 'frozen' | 'open';
    /** @description What the archive's last step did (``null`` without a history writer). */
    ArchiveRun: {
      archived_to: string | null;
      behind: boolean;
      error: string | null;
      last_run_at: string | null;
    };
    /** @description ``GET archive``: whether the archive runs, what it holds and what it costs. */
    ArchiveStatus: {
      bytes_per_year: number | null;
      enabled: boolean;
      months: components['schemas']['ArchiveMonth'][];
      notice: string;
      seasons: components['schemas']['ArchiveGroup'][];
      state: components['schemas']['ArchiveRun'] | null;
      timezone: string;
      total_bytes: number;
      years: components['schemas']['ArchiveGroup'][];
    };
    /** @description One audit row. */
    AuditEvent: {
      action: string;
      actor: string;
      at: string;
      detail: {
        [key: string]: unknown;
      };
      source_ip: string | null;
    };
    /** @description ``GET audit``: audit events in a window. */
    AuditPage: {
      events: components['schemas']['AuditEvent'][];
      from: string;
      limit: number;
      to: string;
    };
    /** @description ``GET auth/me``: the role of the caller and how it was granted; no secrets. */
    AuthMe: {
      admin_configured: boolean;
      /** @enum {string} */
      auth: 'on' | 'off';
      key?: components['schemas']['AuthMeKey'] | null;
      /** @enum {string} */
      role: 'read' | 'operate' | 'admin';
      /** @enum {string} */
      via: 'ingress' | 'basic' | 'token' | 'key' | 'anonymous' | 'open';
    };
    /** @description The API key a caller of ``auth/me`` authenticated with; never its secret. */
    AuthMeKey: {
      expires_at: string | null;
      id: string;
      name: string;
      /** @enum {string} */
      purpose: 'api' | 'mcp';
      /** @enum {string} */
      role: 'read' | 'operate';
    };
    /** @enum {string} */
    AutoVacuumName: 'none' | 'full' | 'incremental';
    /** @enum {string} */
    AwayPhaseName: 'away' | 'returning';
    /** @description An away period. */
    AwayRequest: {
      actor: string;
      at: string;
      comfort_from: string;
      comfort_lead_s: number;
      target_c: number;
      until: string;
    };
    /** @description ``PUT`` and ``DELETE control/away``: the request accepted or ended, and away. */
    AwayResult: {
      away: components['schemas']['AwayStatus'];
      request: components['schemas']['AwayRequest'] | null;
    };
    /** @description Away: settings, phase (away or returning to comfort) and the request. */
    AwayStatus: {
      active: boolean;
      comfort_from: string | null;
      default_lead_s: number;
      default_target_c: number;
      enabled: boolean;
      paused: string | null;
      phase: components['schemas']['AwayPhaseName'] | null;
      request: components['schemas']['AwayRequest'] | null;
      target_c: number | null;
      until: string | null;
    };
    /** @enum {string} */
    BasicsStatusName: 'collecting' | 'provisional' | 'credible';
    /** @description The HeishaMon board: latest ``stats`` numbers, read-error rates and LWT cycles. */
    BoardHealth: {
      age_s: number | null;
      board: string | null;
      firmware: string | null;
      free_heap_bytes: number | null;
      free_memory_pct: number | null;
      known: boolean;
      limits: components['schemas']['BoardLimits'];
      lwt_offline_days: components['schemas']['BoardLwtDay'][];
      mqtt_reconnects: number | null;
      reads: components['schemas']['BoardReads'] | null;
      reconnects_hour: number | null;
      restarts_seen: number;
      rules_active: number | null;
      uptime_s: number | null;
      voltage_v: number | null;
      wifi_pct: number | null;
      wired: boolean;
    };
    /** @description The thresholds of the board alarms. */
    BoardLimits: {
      enabled: boolean;
      free_heap_min_bytes: number;
      read_error_pct_max: number;
      reconnects_per_hour_max: number;
      wifi_min_pct: number;
    };
    /** @description Offline notices of one local day. */
    BoardLwtDay: {
      count: number;
      date: string;
    };
    /** @description Failed pump reads over the last hour, from counter differences. */
    BoardReads: {
      error_pct: number;
      kinds: {
        [key: string]: number;
      };
      reads: number;
      window_s: number;
    };
    /** @description A manual boost: an offset to comfort or an absolute room target, until a time. */
    BoostRequest: {
      actor: string;
      at: string;
      offset_k: number | null;
      target_c: number | null;
      until: string;
    };
    /** @description ``POST`` and ``DELETE control/boost``: the request accepted or ended, and the boost. */
    BoostResult: {
      boost: components['schemas']['BoostStatus'];
      request: components['schemas']['BoostRequest'] | null;
    };
    /** @description The boost: settings, whether it runs (or is paused, and why) and the request. */
    BoostStatus: {
      active: boolean;
      default_k: number;
      default_s: number;
      enabled: boolean;
      paused: string | null;
      remaining_s: number | null;
      request: components['schemas']['BoostRequest'] | null;
      shift_k: number | null;
      target_c: number | null;
    };
    /** @description Today's write budget. */
    Budget: {
      day: string | null;
      limit: number;
      safety_reserve: number;
      used: number;
    };
    /** @enum {string} */
    CaptureRefusalName: 'controlling' | 'in_use' | 'in_progress';
    /** @description One notification channel; only ``configured`` without a notifier. */
    ChannelStatus: {
      configured: boolean;
      failing?: boolean;
      failing_since?: string | null;
      failures_in_row?: number;
      last_error?: components['schemas']['DeliveryError'] | null;
      last_sent?: components['schemas']['Delivery'] | null;
      sent?: number;
      server?: string | null;
      target?: string | null;
    };
    /** @description The outcome of a test notification on one channel. */
    ChannelTest: {
      error: string | null;
      ok: boolean;
    };
    /** @description Checklist items per status. */
    CheckCounts: {
      fail: number;
      ok: number;
      warn: number;
    };
    /** @description One phase of the checklist: readiness, counts and item ids. */
    CheckGroup: {
      counts: components['schemas']['CheckCounts'];
      ids: string[];
      ready: boolean;
    };
    /** @description The checklist per phase. */
    CheckGroups: {
      go_live: components['schemas']['CheckGroup'];
      trial: components['schemas']['CheckGroup'];
    };
    /** @enum {string} */
    CheckPhaseName: 'go_live' | 'trial';
    /** @enum {string} */
    CheckStatusName: 'ok' | 'warn' | 'fail';
    /** @description A command life-cycle event as the adapter reports it (with a decision, a write). */
    CommandEvent: {
      at: string;
      attempt: number;
      detail: string;
      kind: string;
      payload: string | null;
      status: string;
      topic: string | null;
      value: number;
    };
    /** @description One journalled command event (journal column order: ``detail`` last). */
    CommandLogEntry: {
      at: string;
      attempt: number;
      detail: string;
      kind: string;
      payload: string | null;
      status: string;
      topic: string | null;
      value: number;
    };
    /** @description ``GET commands``: command events in a window. */
    CommandsPage: {
      commands: components['schemas']['CommandLogEntry'][];
      from: string;
      limit: number;
      to: string;
    };
    /** @description The last compaction of ``history.db`` (``POST history/compact``). */
    Compaction: {
      error: string | null;
      freed_bytes: number | null;
      last_at: string | null;
      pending: boolean;
      running: boolean;
    };
    /** @description ``POST history/compact``: whether the request was queued, and the state. */
    CompactResult: {
      accepted: boolean;
      compaction: components['schemas']['Compaction'];
    };
    /** @description ``GET config``: the effective configuration. */
    ConfigDoc: {
      applied_version: number;
      fields: {
        [key: string]: components['schemas']['ConfigField'];
      };
      hot_water: components['schemas']['HotWaterState'];
      mode: components['schemas']['ConfigMode'];
      reset_pending: boolean;
      updated_at: string | null;
      updated_by: string | null;
      version: number;
    };
    /** @description ``GET config/export``: the stored values and every non-secret effective value. */
    ConfigExport: {
      app_version: string;
      effective: {
        [key: string]: unknown;
      };
      exported_at: string;
      ovenbird_config: number;
      values: {
        [key: string]: unknown;
      };
      version: number;
    };
    /** @description One field of the configuration: effective value, source, lock, stored value, default. */
    ConfigField: {
      default: unknown;
      locked: boolean;
      source: components['schemas']['ValueSourceName'];
      stored: unknown;
      value: unknown;
    };
    /** @description A configuration version took effect. */
    ConfigMessage: {
      data: components['schemas']['ConfigNotice'];
      /**
       * @description discriminator enum property added by openapi-typescript
       * @enum {string}
       */
      type: 'config';
    };
    /** @description The configured and effective mode, pause and pending reset. */
    ConfigMode: {
      configured: components['schemas']['ModeName'];
      effective: components['schemas']['ModeName'];
      paused: boolean;
      reset_pending: boolean;
    };
    /** @description A configuration version took effect. */
    ConfigNotice: {
      applied_at: string;
      version: number | null;
    };
    /** @description ``GET config/schema``: field definitions, groups, presets per emitter, envelope. */
    ConfigSchema: {
      envelope: components['schemas']['Envelope'];
      fields: {
        [key: string]: components['schemas']['FieldDef'];
      };
      groups: components['schemas']['SchemaGroup'][];
      presets: {
        [key: string]: {
          [key: string]: unknown;
        };
      };
      schema: number;
    };
    /** @description ``GET config/signals``: the signal picker's candidates. */
    ConfigSignals: {
      crosscheck: components['schemas']['SignalCandidate'][];
      energy: components['schemas']['SignalCandidate'][];
      ha: components['schemas']['HaLinkState'];
      liveness: components['schemas']['SignalCandidate'][];
      power: components['schemas']['SignalCandidate'][];
      room: components['schemas']['SignalCandidate'][];
    };
    /** @description A stored configuration version; ``values`` only from ``config/versions/{number}``. */
    ConfigVersion: {
      actor: string;
      applied_at: string | null;
      changed: components['schemas']['VersionChange'][];
      comment: string | null;
      created_at: string;
      origin: components['schemas']['OriginName'];
      values?: {
        [key: string]: unknown;
      };
      version: number;
    };
    /** @description ``GET config/versions``: the newest versions first. */
    ConfigVersions: {
      versions: components['schemas']['ConfigVersion'][];
    };
    /** @description The service's connections. */
    Connections: {
      ha: components['schemas']['HaConnection'];
      integration_token: boolean;
      mqtt: components['schemas']['MqttConnection'];
    };
    /** @description The control loop's state. */
    ControlStatus: {
      adapter: components['schemas']['AdapterStatus'] | null;
      alarms: components['schemas']['Alarm'][];
      away: components['schemas']['AwayStatus'];
      boost: components['schemas']['BoostStatus'];
      config_version: number | null;
      configured_mode: components['schemas']['ModeName'];
      controller: string;
      interval_s: number;
      mode: components['schemas']['ModeName'];
      paused: boolean;
      power: components['schemas']['PowerStatus'];
      publishing: boolean;
      refusals: string[];
      releasing: boolean;
      reset_pending: boolean;
      restored_state: boolean;
      room: components['schemas']['RoomStatus'] | null;
      safety: components['schemas']['Safety'] | null;
      schedule: components['schemas']['ScheduleStatus'];
      stove: components['schemas']['StoveStatus'];
      summer: components['schemas']['SummerStatus'];
      ticks: number;
    };
    /** @description Recent corrective writes against their limit. */
    Corrections: {
      limit: number;
      recent: number;
      window_s: number;
    };
    /** @description Stored decisions of one local day of the window. */
    CoverageDay: {
      date: string;
      decisions: number;
      expected: number;
      first: string | null;
      from: string;
      last: string | null;
      to: string;
    };
    /** @description Stored decisions of one configuration version in the window. */
    CoverageVersion: {
      decisions: number;
      from: string;
      to: string;
      version: number | null;
    };
    /** @enum {string} */
    CriterionStatusName: 'ok' | 'fail' | 'info' | 'unknown';
    /** @description The curve's water temperature on the forecast. */
    CurveOutlook: {
      points: components['schemas']['WeatherPoint'][];
    };
    /** @description ``GET control/dayshift``: the sun day shift's mode, phase, offset and reasons. */
    DayShift: {
      applied_k: number;
      boosted_today: boolean;
      configured: components['schemas']['DayShiftUseName'];
      desired_k: number;
      evaluated_at: string | null;
      experimental: boolean;
      forecast: components['schemas']['DayShiftForecast'] | null;
      guards: components['schemas']['PlanGuardName'][];
      mode: components['schemas']['DayShiftUseName'];
      next_change: components['schemas']['DayShiftNext'] | null;
      offset_k: number;
      on_available: boolean;
      phase: components['schemas']['DayShiftPhaseName'];
      reasons: components['schemas']['DayShiftReasonName'][];
      valid_until: string | null;
      windows: components['schemas']['DayShiftWindows'];
    };
    /** @description What the day shift read of the forecast at its latest evaluation. */
    DayShiftForecast: {
      hours: number;
      issued_at: string | null;
      night_limit_c: number;
      night_min_c: number | null;
      outside_c: number | null;
      outside_limit_c: number;
      outside_min_c: number | null;
      sun_limit_wm2: number;
      sun_wm2: number | null;
    };
    /** @description The next change of phase the day shift's schedule allows. */
    DayShiftNext: {
      at: string;
      phase: components['schemas']['DayShiftPhaseName'];
    };
    /** @enum {string} */
    DayShiftPhaseName: 'idle' | 'boost' | 'setback' | 'recovery' | 'blocked';
    /** @enum {string} */
    DayShiftReasonName:
      | 'off'
      | 'outside_windows'
      | 'sun_forecast'
      | 'sun_low'
      | 'outside_mild'
      | 'outside_cold'
      | 'outside_unknown'
      | 'forecast_missing'
      | 'night_after_boost'
      | 'no_boost_today'
      | 'night_cold'
      | 'recovery_lead'
      | 'room_below_target'
      | 'room_warm'
      | 'forecast_stale'
      | 'room_untrusted'
      | 'stove_active'
      | 'stove_tail'
      | 'away';
    /** @enum {string} */
    DayShiftUseName: 'off' | 'shadow' | 'on';
    /** @description The local windows of the day shift and the end of the coming set-back. */
    DayShiftWindows: {
      comfort_at: string;
      day_end: string;
      day_start: string;
      night_end: string;
      night_start: string;
      setback_end: string | null;
      timezone: string;
    };
    /** @description The dead-man ping; only ``configured`` without a notifier. */
    DeadmanStatus: {
      configured: boolean;
      healthy?: boolean;
      interval_s?: number;
      last_error?: components['schemas']['DeliveryError'] | null;
      last_ok?: string | null;
      last_skip?: string | null;
      pings?: number;
      server?: string | null;
      unhealthy_reason?: string | null;
    };
    /** @description One journalled decision: the summary columns, the arbiter, commands and the record. */
    Decision: {
      arbiter: components['schemas']['ArbiterEntry'][];
      at: string;
      commands: components['schemas']['CommandEvent'][];
      config_version: number | null;
      controller: string;
      ladder: string;
      mode: components['schemas']['ModeName'];
      note: string;
      reason: string;
      record: components['schemas']['DecisionRecord'];
      setpoint: number | null;
    };
    /** @description A new controller decision. */
    DecisionMessage: {
      data: components['schemas']['Decision'];
      /**
       * @description discriminator enum property added by openapi-typescript
       * @enum {string}
       */
      type: 'decision';
    };
    /** @description The core's complete explanation of one controller tick (schema 1). */
    DecisionRecord: {
      actor: string | null;
      at: components['schemas']['RecordInstant'];
      binding: string | null;
      controller: string;
      controller_state: {
        [key: string]: number | string | boolean | null;
      };
      flip_distance: number | null;
      flip_input: string | null;
      inputs_used: components['schemas']['InputRef'][];
      intents: components['schemas']['Intent'][];
      ladder: string;
      mode: components['schemas']['ModeName'];
      note: string;
      pre_round: number | null;
      reason: string;
      schema: number;
      setpoint: number | null;
      terms: components['schemas']['Term'][];
    };
    /** @description ``GET decisions/series``: the controller's decisions as columns over time. */
    DecisionSeries: {
      at: string[];
      binding: (string | null)[];
      config_version: (number | null)[];
      curve: (number | null)[];
      cycling_floor: (number | null)[];
      from: string;
      ladder: (string | null)[];
      other: (number | null)[];
      plan: (number | null)[];
      pre_round: (number | null)[];
      reason: (string | null)[];
      room_feedback: (number | null)[];
      safety_delta: (number | null)[];
      safety_high: (number | null)[];
      safety_low: (number | null)[];
      setpoint: (number | null)[];
      start_ramp: (number | null)[];
      step: number;
      stove: (number | null)[];
      to: string;
    };
    /** @description ``GET decisions/latest``: the newest decision and the control state. */
    DecisionsLatest: {
      control: components['schemas']['ControlStatus'] | null;
      decision: components['schemas']['Decision'] | null;
    };
    /** @description ``GET decisions``: decisions in a window. */
    DecisionsPage: {
      decisions: components['schemas']['Decision'][];
      from: string;
      limit: number;
      to: string;
    };
    /**
     * @description The live defrost as the safety monitor latched it at its start.
     *
     *     ``mode`` is the deice mode the unit picks (1: reverse cycle, water pump running;
     *     2: hot gas, water pump off by design); ``None`` for an unknown model. Everything
     *     but ``active`` is ``None`` outside a defrost; ``max_s`` is the ``defrost_stuck``
     *     limit in effect.
     */
    DefrostState: {
      active: boolean;
      inlet_at_start_c: number | null;
      max_s: number | null;
      mode: (1 | 2) | null;
      outside_at_start_c: number | null;
      since: string | null;
    };
    /** @description The last notification accepted (by one channel, or by every configured channel). */
    Delivery: {
      at: string;
      title: string;
    };
    /**
     * @description The last failed send or ping.
     *
     *     ``channel`` names the channel of a failed send in the notifier-wide ``last_error``.
     */
    DeliveryError: {
      at: string;
      channel?: components['schemas']['NotifyChannelName'];
      error: string;
    };
    /** @description A derived signal with the reason it has no value. */
    Derived: {
      reason: string | null;
      value: number | string | boolean | null;
    };
    /** @enum {string} */
    DirectionName: 'above' | 'below';
    /** @description ``GET shadow/divergence``: ovenbird against the pump's setpoint, with episodes. */
    Divergence: {
      days: components['schemas']['DivergenceDay'][];
      episodes: components['schemas']['Episode'][];
      episodes_total: number;
      from: string;
      series: components['schemas']['DivergenceSeries'];
      signal: string;
      step: number;
      summary: components['schemas']['DivergenceSummary'];
      threshold_k: number;
      timezone: string;
      to: string;
    };
    /** @description The divergence of one local day. */
    DivergenceDay: {
      bias_k: number | null;
      compared_minutes: number;
      coverage: number;
      date: string;
      episodes: number;
      from: string;
      gap_minutes: number;
      hours_over: number;
      longest_episode_min: number;
      max_abs_k: number | null;
      mean_abs_k: number | null;
      minutes: number;
      to: string;
    };
    /** @description Ovenbird's and the pump's setpoints as columns over time. */
    DivergenceSeries: {
      at: string[];
      diff: (number | null)[];
      max_abs: (number | null)[];
      mode: (string | null)[];
      ovenbird: (number | null)[];
      pump: (number | null)[];
      writer: (string | null)[];
    };
    /** @description Ovenbird against the pump's setpoint over the window. */
    DivergenceSummary: {
      bias_k: number | null;
      compared_minutes: number;
      coverage: number;
      episodes: number;
      gap_minutes: number;
      hours_over: number;
      longest_episode_min: number;
      max_abs_k: number | null;
      mean_abs_k: number | null;
      minutes: number;
    };
    /** @description The emitter figure ``Q = K x (T_water - T_room)`` and what it implies. */
    Emitter: {
      balance_in_range: boolean | null;
      balance_mean_water_c: number | null;
      balance_supply_c: number | null;
      days_used: number;
      flow_l_min: number | null;
      hours_used: number;
      k_high_w_per_k: number | null;
      k_low_w_per_k: number | null;
      k_w_per_k: number | null;
      reasons: components['schemas']['EmitterReasonName'][];
      room_c: number;
      setpoint_max_c: number;
      setpoint_min_c: number;
      span_k: number | null;
      status: components['schemas']['BasicsStatusName'];
      table: components['schemas']['EmitterRow'][];
    };
    /** @enum {string} */
    EmitterReasonName:
      | 'no_room_signal'
      | 'too_few_hours'
      | 'slope_not_positive'
      | 'slope_implausible'
      | 'too_uncertain'
      | 'few_hours'
      | 'narrow_span';
    /** @description Expected steady heat at one supply temperature, next to the heat loss now. */
    EmitterRow: {
      heat_w: number;
      high_w: number;
      loss_now_w: number | null;
      low_w: number;
      margin_w: number | null;
      mean_water_c: number;
      supply_c: number;
    };
    /** @description The safety envelope around the heating curve. */
    Envelope: {
      above_k: number;
      below_k: number;
      curve: [number, number][];
    };
    /** @description The envelope band at the current outside temperature. */
    EnvelopeBand: {
      high_c: number;
      low_c: number;
      outside_c: number;
    };
    /** @description An admin's confirmation of the recorded corrections (who, when, how many it covered). */
    EnvelopeConfirmation: {
      at: string | null;
      by: string | null;
      count: number;
    };
    /** @description Ovenbird's corrective writes against their limit, and in total. */
    EnvelopeCorrections: {
      limit: number;
      recent: number;
      total: number;
      window_s: number;
    };
    /** @description The last correction of the pump's envelope rule ovenbird recognised. */
    EnvelopeEvidence: {
      at: string | null;
      from_c: number;
      high_c: number;
      low_c: number;
      outside_c: number | null;
      to_c: number;
    };
    /** @description ``POST trial/envelope-proof``: the envelope rule after the confirmation or clearing. */
    EnvelopeProofResult: {
      envelope_rule: components['schemas']['EnvelopeRule'];
    };
    /**
     * @description Whether the pump's own envelope rule is declared, recorded acting and confirmed.
     *
     *     ``recorded``: corrections recorded from broker readings, not yet confirmed by an admin;
     *     ``proven``: an admin confirmed them (``confirmed``).
     */
    EnvelopeRule: {
      adopted: number | null;
      confirmed: components['schemas']['EnvelopeConfirmation'] | null;
      count: number;
      first: components['schemas']['EnvelopeEvidence'] | null;
      first_at: string | null;
      installed: boolean;
      last: components['schemas']['EnvelopeEvidence'] | null;
      state: components['schemas']['EnvelopeStateName'];
    };
    /** @enum {string} */
    EnvelopeStateName: 'not_declared' | 'declared' | 'recorded' | 'proven';
    /** @description A bearer token from the service's environment: shown, never managed in the app. */
    EnvironmentToken: {
      role: components['schemas']['KeyRoleName'];
      set: boolean;
      /** @constant */
      source: 'environment';
      variable: string;
    };
    /** @description The environment variables of the two bearer tokens. */
    EnvTokensEnv: {
      operate: string;
      read: string;
    };
    /** @description A run of minutes with a divergence above the threshold. */
    Episode: {
      end: string;
      /** @enum {string} */
      ended_by: 'open' | 'gap' | 'converged';
      explained: components['schemas']['EpisodeNote'] | null;
      max_abs_k: number;
      max_diff_k: number;
      minutes: number;
      mode: string | null;
      ovenbird_c: number | null;
      pump_c: number | null;
      reason: string | null;
      reason_at_max: string | null;
      start: string;
      writer: string | null;
    };
    /** @enum {string} */
    EpisodeEndName: 'open' | 'gap' | 'converged';
    /** @description A stored explanation of an episode. */
    EpisodeMark: {
      at: string;
      by: string | null;
      note: string;
      start: string;
      start_ts: number;
    };
    /** @description Why an episode is explained, by whom and when. */
    EpisodeNote: {
      at: string | null;
      by: string | null;
      note: string | null;
      start: string | null;
    };
    /** @description ``POST shadow/episodes/explain``: the mark, ``null`` after a removal. */
    ExplainResult: {
      explained: components['schemas']['EpisodeMark'] | null;
    };
    /** @description One switchable feature and its state. */
    FeatureEntry: {
      active: boolean;
      enabled: boolean;
      experimental: boolean;
      id: components['schemas']['FeatureName'];
      on_available: boolean;
      state: components['schemas']['FeatureStateName'];
    };
    /** @enum {string} */
    FeatureName:
      | 'weather_compensation'
      | 'room_feedback'
      | 'slow_start'
      | 'minimum_run'
      | 'pump_duty'
      | 'quiet'
      | 'stove'
      | 'dayshift'
      | 'summer'
      | 'away'
      | 'boost'
      | 'house_basics'
      | 'starts_alarm';
    /** @description ``GET control/features``: every feature with its state. */
    Features: {
      features: components['schemas']['FeatureEntry'][];
      mode: components['schemas']['ModeName'];
    };
    /** @enum {string} */
    FeatureStateName: 'off' | 'shadow' | 'on' | 'active_now';
    /** @description The schema of one configuration field. */
    FieldDef: {
      display: string | null;
      editable: boolean;
      env: string;
      exclusive_max: boolean;
      exclusive_min: boolean;
      feature: components['schemas']['FeatureName'] | null;
      group: string;
      level_max?: number;
      level_min?: number;
      max: number | null;
      max_items?: number;
      max_points?: number;
      min: number | null;
      min_points?: number;
      nullable: boolean;
      options?: string[];
      outside_max?: number;
      outside_min?: number;
      preset_default: boolean;
      read_only: boolean;
      soft_max: number | null;
      soft_min: number | null;
      step: number | null;
      tier: components['schemas']['TierName'];
      type: components['schemas']['FieldTypeName'];
      unit: string | null;
    };
    /** @enum {string} */
    FieldTypeName:
      | 'number'
      | 'integer'
      | 'boolean'
      | 'string'
      | 'enum'
      | 'curve'
      | 'windows'
      | 'schedule'
      | 'list'
      | 'secret'
      | 'signal'
      | 'signal_list'
      | 'mqtt_inputs'
      | 'retention';
    /** @description Bias and mean absolute error of the stored forecasts per lead. */
    ForecastError: {
      bias_k: (number | null)[];
      lead_h: number[];
      mae_k: (number | null)[];
      n: number[];
    };
    ForecastPoint: [string, number | null, number | null, number | null, number | null];
    /** @description The forecast hours: time, temperature, radiation, cloud cover, wind. */
    ForecastSeries: {
      points: components['schemas']['ForecastPoint'][];
      step: number;
    };
    /** @enum {string} */
    Format: 'json' | 'csv';
    /** @description The environment variables of the publish gates. */
    GatesEnv: {
      allow_commands: string;
      command_brokers: string;
      control_mode: string;
      simulation: string;
    };
    /** @enum {string} */
    Grouping: 'month' | 'year' | 'season';
    /** @description The Home Assistant link (``connected`` ``null`` when not configured). */
    HaConnection: {
      configured: boolean;
      connected: boolean | null;
    };
    /** @description ``PUT config/ha``: the configuration after the connection change. */
    HaConnectionResult: {
      config: components['schemas']['ConfigDoc'];
    };
    /** @description What a connection test found for one ``ha/`` signal. */
    HaEntityCheck: {
      entity_id: string;
      found: boolean;
      problem: string | null;
      signal: string;
      state: string | null;
      unit: string | null;
      value: number | null;
    };
    /** @description Whether Home Assistant is configured and connected, and its temperature unit. */
    HaLinkState: {
      enabled: boolean;
      link_up: boolean;
      temperature_unit?: string | null;
    };
    /** @enum {string} */
    HaTestErrorCode:
      | 'invalid_url'
      | 'not_configured'
      | 'token_required'
      | 'unreachable'
      | 'auth_failed'
      | 'http_error'
      | 'protocol'
      | 'timeout'
      | 'websocket';
    /** @description ``POST config/ha/test``: the outcome of a read-only connection test. */
    HaTestResult: {
      auth_ok: boolean | null;
      entities: components['schemas']['HaEntityCheck'][];
      error: string | null;
      error_code: components['schemas']['HaTestErrorCode'] | null;
      ha_version: string | null;
      latency_ms: number | null;
      metric: boolean | null;
      ok: boolean;
      reachable: boolean;
      temperature_unit: string | null;
      url: string | null;
    };
    /** @description ``GET health``: liveness, readiness, version and the component checks. */
    Health: {
      api_version: number;
      checks: components['schemas']['HealthChecks'];
      live: boolean;
      ready: boolean;
      version: string;
    };
    /** @description The component checks of ``health``. */
    HealthChecks: {
      alarms: string;
      /** @enum {string} */
      ha: 'connected' | 'disconnected' | 'disabled';
      /** @enum {string} */
      heishamon: 'alive' | 'dead';
      /** @enum {string} */
      history: 'ok' | 'starting' | 'error';
      /** @enum {string} */
      mqtt: 'connected' | 'disconnected';
      weather: string;
    };
    /** @description The health body, whenever it changed. */
    HealthMessage: {
      data: components['schemas']['Health'];
      /**
       * @description discriminator enum property added by openapi-typescript
       * @enum {string}
       */
      type: 'health';
    };
    /** @description Heat into the space-heating loop now and over the last 24 h. */
    HeatDelivered: {
      coverage_24h: number;
      mean_24h_w: number | null;
      now_reason: components['schemas']['HeatNowReasonName'] | null;
      now_w: number | null;
    };
    /** @description The heat-loss fit ``P = H x dT - G``; the figures are ``null`` while collecting. */
    HeatLoss: {
      balance_c: number | null;
      balance_offset_k: number | null;
      days_used: number;
      excluded: components['schemas']['HeatLossExclusions'];
      first_date: string | null;
      h_high_w_per_k: number | null;
      h_low_w_per_k: number | null;
      h_w_per_k: number | null;
      last_date: string | null;
      near_balance_points: number;
      offset_w: number | null;
      outlier_points: number;
      outside_max_c: number | null;
      outside_min_c: number | null;
      points: components['schemas']['HeatLossPoint'][];
      points_used: number;
      reasons: components['schemas']['HeatLossReasonName'][];
      residual_w: number | null;
      room_mean_c: number | null;
      span_k: number | null;
      status: components['schemas']['BasicsStatusName'];
    };
    /** @description Complete days with data left out of the heat-loss fit, by reason. */
    HeatLossExclusions: {
      away: number;
      low_coverage: number;
      no_heating: number;
      stove: number;
    };
    /** @description One 48 h window (two consecutive local days) of the heat-loss fit. */
    HeatLossPoint: {
      delta_k: number;
      first_date: string;
      heat_w: number;
      last_date: string;
      outside_c: number;
      room_c: number;
      use: components['schemas']['PointUseName'];
    };
    /** @enum {string} */
    HeatLossReasonName:
      | 'no_room_signal'
      | 'too_few_days'
      | 'span_too_small'
      | 'slope_not_positive'
      | 'slope_implausible'
      | 'too_uncertain'
      | 'few_days'
      | 'narrow_span';
    /** @enum {string} */
    HeatNowReasonName: 'hot_water' | 'unknown';
    /** @description How much heat the house gets from the heat pump. */
    HeatPumpHeat: {
      delivered: components['schemas']['HeatDelivered'];
      emitter: components['schemas']['Emitter'];
    };
    /** @description HeishaMon's heartbeat and last will. */
    HeishamonLink: {
      alive: boolean;
      last_heartbeat_age: number | null;
      lwt: ('Online' | 'Offline') | null;
    };
    /** @description ``GET history``: the requested signals over a window. */
    History: {
      from: string;
      series: {
        [key: string]: components['schemas']['HistorySeries'];
      };
      step: number;
      to: string;
    };
    /** @description One signal's points (``[time, value]``). */
    HistorySeries: {
      points: [string, number | string | boolean | null][];
      unit: string | null;
    };
    /** @description ``GET history/signals``: every signal with stored history. */
    HistorySignals: {
      signals: components['schemas']['StoredSignal'][];
    };
    /** @description ``GET history/storage``: sizes, ranges, the projection and the compaction state. */
    HistoryStorage: {
      auto_vacuum: components['schemas']['AutoVacuumName'];
      compaction: components['schemas']['Compaction'] | null;
      files: components['schemas']['StorageFiles'];
      growth_bytes_per_year: number | null;
      preset: components['schemas']['PresetName'] | null;
      presets: components['schemas']['RetentionPreset'][];
      projected_bytes: number | null;
      reclaimable_bytes: number;
      resolutions: components['schemas']['StorageResolution'][];
      tables: components['schemas']['StorageTable'][];
    };
    /** @description Whether the UI shows hot water: the setting, the pump's report and the outcome. */
    HotWaterState: {
      installed: boolean | null;
      /** @enum {string} */
      setting: 'auto' | 'on' | 'off';
      shown: boolean;
    };
    /** @description ``GET insight/house-curve``: the learned house curve and its parts. */
    HouseCurve: {
      active: components['schemas']['HouseCurveParams'] | null;
      attempted_at: string | null;
      backtest: components['schemas']['HouseCurveBacktestDay'][];
      candidate: components['schemas']['HouseCurveCandidate'] | null;
      computed_at: string | null;
      curves: components['schemas']['HouseCurveCurves'];
      floor: components['schemas']['HouseCurveFloor'];
      learner_error: string | null;
      loss: components['schemas']['HouseCurveLoss'];
      /** @enum {string} */
      mode: 'off' | 'advise' | 'on';
      now: components['schemas']['HouseCurveNow'];
      previous: components['schemas']['HouseCurveParams'] | null;
      /** @enum {string} */
      status: 'collecting' | 'candidate' | 'approved' | 'fallback';
      why_not: string[];
    };
    /** @description ``POST control/house-curve/approve`` and ``rollback``: the parameters now approved. */
    HouseCurveActive: {
      active: components['schemas']['HouseCurveParams'] | null;
    };
    /** @description What the curve would have asked on one day against the mean setpoint that held. */
    HouseCurveBacktestDay: {
      asked_c: number;
      date: string;
      error_k: number;
      held_c: number;
    };
    /** @description 95 % bands ``[low, high]`` of the uncertain parameters (``null``: unknown). */
    HouseCurveBands: {
      c_cycle: number[] | null;
      g: number[] | null;
      h: number[] | null;
      sun: number[] | null;
    };
    /** @description A learned candidate: its parameters plus the learner's summary. */
    HouseCurveCandidate: {
      approved_at: string | null;
      approved_by: string | null;
      band_at_minus10_k: number | null;
      bands: components['schemas']['HouseCurveBands'];
      c_cycle_k: number | null;
      c_full_k: number | null;
      candidate_id: string | null;
      created_at: string;
      credible: boolean;
      days_used: number | null;
      edited: boolean;
      flow_lpm: number | null;
      g_w: number | null;
      h_w_per_k: number | null;
      id: string;
      k_w_per_k: number | null;
      priors: string[];
      q_full_w: number | null;
      reasons: string[];
      sources: {
        [key: string]: 'prior' | 'fit_other_controller' | 'fit_ovenbird';
      };
      span_k: number | null;
      /** @enum {string} */
      status: 'pending' | 'approved' | 'superseded' | 'rejected';
      sun_w_per_wm2: number | null;
    };
    /** @description Water temperature over outside temperature: configured, active and candidate. */
    HouseCurveCurves: {
      active: (number | null)[] | null;
      candidate: (number | null)[] | null;
      candidate_high: (number | null)[] | null;
      candidate_low: (number | null)[] | null;
      configured: (number | null)[];
      measured_range: number[] | null;
      outside_c: number[];
    };
    /** @description The floor figure and the cycling calibration. */
    HouseCurveFloor: {
      c_cycle_k: number | null;
      c_full_k: number | null;
      k_s_w_per_k: number | null;
      k_w_per_k: number | null;
      priors: string[];
      q_full_w: number | null;
      table: components['schemas']['HouseCurveFloorRow'][];
    };
    /** @description Supply over room at one heat, with the cycling lift in it. */
    HouseCurveFloorRow: {
      cycling_k: number | null;
      heat_w: number | null;
      water_minus_room_k: number | null;
    };
    /** @description ``GET insight/house-curve/forecast``: the house curve hour by hour. */
    HouseCurveForecast: {
      bias_k: number | null;
      hours: components['schemas']['HouseCurveForecastHour'][];
      parameters: ('active' | 'candidate') | null;
      /** @enum {string} */
      source: 'forecast' | 'stale' | 'missing';
    };
    /** @description One hour of the forecast house curve. */
    HouseCurveForecastHour: {
      actual_setpoint_c: number | null;
      at: string;
      configured_curve_c: number | null;
      correction_k: number | null;
      expected_setpoint_c: number | null;
      house_curve_c: number | null;
      outside_effective_c: number | null;
      outside_forecast_c: number | null;
      outside_measured_c: number | null;
      q_w: number | null;
      sun_wm2: number | null;
    };
    /** @description The heat loss: the daily points, the line and today. */
    HouseCurveLoss: {
      line: components['schemas']['HouseCurveLossLine'] | null;
      points: components['schemas']['HouseCurveLossPoint'][];
      today: components['schemas']['HouseCurveLossToday'] | null;
    };
    /** @description The fitted heat loss over outside temperature with its band. */
    HouseCurveLossLine: {
      high_w: (number | null)[];
      loss_w: (number | null)[];
      low_w: (number | null)[];
      outside_c: number[];
    };
    /** @description One local day of the heat-loss fit. */
    HouseCurveLossPoint: {
      date: string;
      excluded:
        | ('low_coverage' | 'stove' | 'away' | 'no_heating' | 'hot_water' | 'no_data' | 'today')
        | null;
      heat_w: number | null;
      outside_c: number | null;
      room_c: number | null;
      /** @enum {string} */
      source: 'shadow' | 'ovenbird' | 'other';
      sun_wm2: number | null;
    };
    /** @description The loss at today's outside temperature. */
    HouseCurveLossToday: {
      loss_w: number | null;
      outside_c: number | null;
    };
    /** @description The house curve's parts at the latest decision. */
    HouseCurveNow: {
      clamp: ('deviation_low' | 'deviation_high' | 'safety_low' | 'safety_high') | null;
      clamp_basis: ('effective' | 'measured') | null;
      configured_curve_c: number | null;
      cycling_k: number | null;
      floor_k: number | null;
      house_curve_c: number | null;
      outside_effective_c: number | null;
      outside_measured_c: number | null;
      outside_source: string;
      q_w: number | null;
      room_pi_k: number | null;
      setpoint_c: number | null;
      sun_wm2: number | null;
      target_c: number | null;
    };
    /** @description The parameters of a house curve, where each comes from and their bands. */
    HouseCurveParams: {
      approved_at: string | null;
      approved_by: string | null;
      bands: components['schemas']['HouseCurveBands'];
      c_cycle_k: number | null;
      c_full_k: number | null;
      candidate_id: string | null;
      edited: boolean;
      flow_lpm: number | null;
      g_w: number | null;
      h_w_per_k: number | null;
      k_w_per_k: number | null;
      priors: string[];
      q_full_w: number | null;
      sources: {
        [key: string]: 'prior' | 'fit_other_controller' | 'fit_ovenbird';
      };
      sun_w_per_wm2: number | null;
    };
    /** @description ``POST control/house-curve/refit``: the run started. */
    HouseCurveRefit: {
      accepted: boolean;
      next_allowed_at: string;
    };
    HTTPValidationError: {
      detail?: components['schemas']['ValidationError'][];
    };
    /** @description The command published and not yet verified. */
    InFlight: {
      attempt: number;
      corrective: boolean;
      kind: string;
      sent_at: string;
      value: number;
    };
    /** @description An input a decision used, with its provenance. */
    InputRef: {
      age: number | null;
      fresh: boolean;
      issued: string | null;
      signal: string;
      source: string | null;
      value: number | string | boolean | null;
    };
    /** @description ``GET insight/basics``: heat loss and heat from the heat pump (``null`` parts when off). */
    InsightBasics: {
      by_weather: components['schemas']['WeatherBinRow'][] | null;
      computed_at: string | null;
      design_outside_c: number;
      enabled: boolean;
      heat_loss: components['schemas']['HeatLoss'] | null;
      heat_pump: components['schemas']['HeatPumpHeat'] | null;
      loss_now: components['schemas']['LossNow'] | null;
      room_signal: string | null;
      timezone: string;
    };
    /** @description ``GET insight/daily``: the last days, oldest first. */
    InsightDaily: {
      band_below_k: number;
      days: components['schemas']['InsightDay'][];
      room_signal: string | null;
      timezone: string;
    };
    /** @description One local day of energy, runs, temperatures and comfort. */
    InsightDay: {
      below_comfort_kh: number | null;
      comfort_c: number;
      compressor_starts: number | null;
      cop: number | null;
      coverage: number;
      date: string;
      defrost_s: number | null;
      defrosts: number | null;
      dhw_electric_kwh: number | null;
      dhw_heat_kwh: number | null;
      dhw_runs: number | null;
      dhw_s: number | null;
      electric_kwh: number | null;
      from: string;
      heat_kwh: number | null;
      hours: number;
      outside_mean_c: number | null;
      outside_min_c: number | null;
      partial: boolean;
      room_mean_c: number | null;
      room_min_c: number | null;
      run_s: number | null;
      setpoint_changes: number | null;
      setpoint_mean_c: number | null;
      thermostatic_starts: number | null;
      to: string;
      /** @description Sent commands that day; None for days before the command journal retention. */
      writes: number | null;
    };
    /** @description One month, year or heating season: energy, COP, degree days, grid and solar. */
    InsightPeriod: {
      archive_days: number;
      cop: number | null;
      coverage: number;
      data_days: number;
      days: number;
      defrosts: number | null;
      electric_kwh: number | null;
      from: string;
      grid_estimated: boolean;
      grid_export_kwh: number | null;
      grid_import_kwh: number | null;
      hdd: number | null;
      hdd_days: number;
      hdd_normal: number | null;
      heat_kwh: number | null;
      hp_pv_kwh: number | null;
      hp_pv_share: number | null;
      id: string;
      kwh_per_hdd: number | null;
      label: string;
      outside_mean_c: number | null;
      partial: boolean;
      pv_kwh: number | null;
      scop: number | null;
      self_consumed_kwh: number | null;
      self_consumption_share: number | null;
      starts: number | null;
      to: string;
    };
    /** @description ``GET insight/periods``: periods oldest first, the scatter points and the season curves. */
    InsightPeriods: {
      archive: components['schemas']['WeatherArchiveState'];
      /** @enum {string} */
      by: 'month' | 'year' | 'season';
      curves: components['schemas']['SeasonCurve'][];
      hdd_base_c: number;
      hdd_weighted: boolean;
      periods: components['schemas']['InsightPeriod'][];
      points: components['schemas']['PeriodPoint'][];
      timezone: string;
    };
    /** @description ``GET insight/runs``: compressor runs per local day and in total. */
    InsightRuns: {
      days: components['schemas']['RunDay'][];
      short_run_min: number;
      signal: string;
      timezone: string;
      total: components['schemas']['RunStats'];
    };
    /** @description A command intent returned with a decision record. */
    Intent: {
      kind: string;
      reason: string;
      value: number;
    };
    /** @enum {string} */
    KeyPurposeName: 'api' | 'mcp';
    /** @enum {string} */
    KeyRoleName: 'read' | 'operate';
    /** @enum {string} */
    KeyStateName: 'active' | 'expired' | 'revoked';
    /** @enum {string} */
    LayoutName: 'long' | 'wide';
    /** @description ``POST live/ticket``: a single-use pass for the WebSocket. */
    LiveTicket: {
      expires_in: number;
      ticket: string;
    };
    /** @description The environment variables of the login. */
    LoginEnv: {
      admin_password: string;
      admin_username: string;
      auth: string;
      ingress: string;
      trusted_proxies: string;
    };
    /** @description The heat loss at one outside and room temperature, with its 95 % band. */
    LossEstimate: {
      at: string | null;
      beyond_data: boolean;
      delta_k: number;
      high_w: number;
      loss_w: number;
      low_w: number;
      outside_c: number;
      room_c: number;
    };
    /** @description The heat loss now, at the coming night's forecast minimum and at the design temperature. */
    LossNow: {
      design: components['schemas']['LossEstimate'] | null;
      forecast_available: boolean;
      night: components['schemas']['LossEstimate'] | null;
      now: components['schemas']['LossEstimate'] | null;
      outside_source: components['schemas']['OutsideSourceName'] | null;
      room_source: components['schemas']['RoomSourceName'];
    };
    /** @description ``POST control/pause`` and ``control/resume``: the new mode and the control state. */
    ModeChange: {
      control: components['schemas']['ControlStatus'] | null;
      mode: components['schemas']['ConfigMode'];
    };
    /** @enum {string} */
    ModeName: 'off' | 'shadow' | 'auto' | 'manual';
    /** @description The result of one safety monitor. */
    Monitor: {
      code: string;
      direction: components['schemas']['DirectionName'] | null;
      limit: number | null;
      message: string;
      severity: components['schemas']['SeverityName'];
      since: string | null;
      status: components['schemas']['MonitorState'];
      unit: string | null;
      value: number | string | null;
    };
    /** @enum {string} */
    MonitorState: 'ok' | 'pending' | 'active' | 'unknown';
    /**
     * @description The last broker change: ``idle``, ``applying``, ``applied``, ``reverted`` or ``failed``.
     *
     *     ``failed``: the change gave no live HeishaMon data and putting the previous broker
     *     back failed (alarm ``mqtt_revert_failed``).
     */
    MqttApplyState: {
      at: string | null;
      message: string | null;
      /** @enum {string} */
      state: 'idle' | 'applying' | 'applied' | 'reverted' | 'failed';
    };
    /** @description The MQTT link and HeishaMon. */
    MqttConnection: {
      connected: boolean;
      heishamon_alive: boolean;
      heishamon_base: string;
      tls: boolean;
    };
    /** @description ``PUT config/mqtt``: the configuration and the link after the change. */
    MqttConnectionResult: {
      config: components['schemas']['ConfigDoc'];
      mqtt: components['schemas']['MqttStatus'];
    };
    /** @description ``GET config/mqtt``: the broker link and the last change made in the app. */
    MqttStatus: {
      apply: components['schemas']['MqttApplyState'];
      base: string;
      commands_enabled: boolean;
      connected: boolean;
      heishamon_messages: number;
      host: string;
      port: number;
    };
    /** @enum {string} */
    MqttTestErrorCode:
      'invalid' | 'unreachable' | 'tls' | 'auth_failed' | 'refused' | 'timeout' | 'no_heishamon';
    /** @description ``POST config/mqtt/test``: the outcome of a subscribe-only broker test. */
    MqttTestResult: {
      base: string;
      connected: boolean;
      error: string | null;
      error_code: components['schemas']['MqttTestErrorCode'] | null;
      heishamon: boolean;
      host: string;
      latency_ms: number | null;
      ok: boolean;
      port: number;
      topic: string | null;
    };
    /**
     * @description ``GET notifications/status``: what is configured, sent and failing (no secrets).
     *
     *     The service always sends ``configured`` and ``channels``; the schema keeps them
     *     optional, like ``health.failing_channels``, so a client of the earlier shape still
     *     type-checks.
     */
    NotificationStatus: {
      channels?: components['schemas']['NotifyChannels'];
      configured?: boolean;
      deadman: components['schemas']['DeadmanStatus'];
      health?: components['schemas']['NotifyHealth'];
      ntfy: components['schemas']['NtfyStatus'];
    };
    /** @enum {string} */
    NotifyChannelName: 'ntfy' | 'telegram' | 'home_assistant';
    /** @description Every notification channel. */
    NotifyChannels: {
      home_assistant: components['schemas']['ChannelStatus'];
      ntfy: components['schemas']['ChannelStatus'];
      telegram: components['schemas']['ChannelStatus'];
    };
    /** @description ``PUT config/notify``: the configuration after the notification channels changed. */
    NotifyConnectionResult: {
      config: components['schemas']['ConfigDoc'];
    };
    /** @description Whether alarms reach the phone. */
    NotifyHealth: {
      deadman_state: string;
      failing_channels?: components['schemas']['NotifyChannelName'][];
      failing_since: string | null;
      failures_in_row: number;
      pending: string[];
      reason: string | null;
      state: components['schemas']['NotifyStateName'];
    };
    /** @enum {string} */
    NotifyStateName: 'not_configured' | 'untested' | 'ok' | 'failing';
    /**
     * @description The outcome of a test notification or dead-man ping; ``channels`` per channel tried.
     *
     *     ``channels`` is absent in a test kept from before there were several channels and in
     *     a dead-man test; ``channel`` names the one target of a test that asked for one.
     */
    NotifyTest: {
      at: string;
      by: string | null;
      channel?: components['schemas']['NotifyTestTarget'];
      channels?: {
        [key: string]: components['schemas']['ChannelTest'];
      };
      error: string | null;
      ok: boolean;
    };
    /** @description ``POST notifications/test``: the test's outcome and the status after it. */
    NotifyTestResult: {
      status: components['schemas']['NotificationStatus'];
      test: components['schemas']['NotifyTest'];
    };
    /** @enum {string} */
    NotifyTestTarget: 'ntfy' | 'telegram' | 'home_assistant' | 'deadman';
    /** @description A go-live item that is not ok. */
    NotReady: {
      id: string;
      message: string;
    };
    /**
     * @description ntfy, and the notifier's counters, settings and outcomes; ``configured`` alone without one.
     *
     *     ``configured``, ``server`` and ``token`` are ntfy's own; the other keys describe the
     *     notifier as a whole, across all channels.
     */
    NtfyStatus: {
      clear_hold_s?: number;
      configured: boolean;
      deferred?: number;
      dropped?: number;
      events?: boolean;
      language?: string;
      last_error?: components['schemas']['DeliveryError'] | null;
      last_sent?: components['schemas']['Delivery'] | null;
      last_test?: components['schemas']['NotifyTest'] | null;
      min_severity?: string;
      queued?: number;
      rate_limit_per_hour?: number;
      rate_limits?: {
        [key: string]: number;
      };
      retries?: number;
      sent?: number;
      server?: string | null;
      suppressed?: number;
      test_spacing_s?: number;
      token?: boolean;
    };
    /** @description The candidate replayed over the recorded decisions (open loop). */
    OpenLoopRun: {
      from: string;
      identity_first_mismatch: string | null;
      identity_mismatches: number;
      identity_ok: boolean;
      identity_ticks: number;
      limitations: string[];
      open_loop: boolean;
      series: components['schemas']['OpenLoopSeries'];
      skipped: number;
      summary: components['schemas']['OpenLoopSummary'];
      ticks: number;
      to: string;
    };
    /** @description The recorded and replayed setpoints of the window. */
    OpenLoopSeries: {
      at: string[];
      candidate: (number | null)[];
      candidate_pre_round: (number | null)[];
      recorded: (number | null)[];
    };
    /** @description How the candidate differs from what was recorded. */
    OpenLoopSummary: {
      binding: {
        [key: string]: number;
      };
      budget: number;
      changes_candidate: number;
      changes_recorded: number;
      ladder: {
        [key: string]: number;
      };
      max_diff_k: number;
      mean_diff_k: number;
      min_diff_k: number;
      share_feedback_limited: number;
      share_safety_clamped: number;
      writes_per_day: number;
    };
    /** @enum {string} */
    OriginName: 'ui' | 'rollback' | 'seed' | 'reset';
    /** @enum {string} */
    OutsideSourceName: 'filtered' | 'measured';
    /** @enum {string} */
    OwnerName: 'operator' | 'controller' | 'pump';
    /** @description What the forecast said at a fixed lead for the hours that passed. */
    PastForecast: {
      lead_h: number;
      points: components['schemas']['WeatherPoint'][];
    };
    /** @description One day with heat and degree days (a point of the heat against degree days scatter). */
    PeriodPoint: {
      date: string;
      electric_kwh: number | null;
      hdd: number;
      heat_kwh: number;
      outside_mean_c: number;
      season: string;
    };
    /** @enum {string} */
    PlanGuardName: 'forecast_stale' | 'room_untrusted' | 'stove_active' | 'stove_tail' | 'away';
    /** @enum {string} */
    PointUseName: 'used' | 'outlier' | 'near_balance';
    /** @enum {string} */
    PowerCauseName: 'stove' | 'summer' | 'schedule';
    /** @enum {string} */
    PowerModeName: 'absolute' | 'relative';
    /** @description The pump's power: the wall panel, ovenbird's power-off rule and its episode. */
    PowerStatus: {
      enabled: boolean;
      min_off_s: number;
      min_on_s: number;
      mode: components['schemas']['PowerModeName'];
      off_c: number;
      off_k: number;
      on_c: number;
      on_k: number;
      owner: components['schemas']['PowerCauseName'] | null;
      pump: components['schemas']['PumpPowerName'];
      schedule: boolean;
      shadow: boolean;
      since: string | null;
      stove: boolean;
      summer: boolean;
      switching: components['schemas']['PowerSwitchName'] | null;
      wall_override: boolean;
    };
    /** @enum {string} */
    PowerSwitchName: 'off' | 'on';
    /** @enum {string} */
    PresetName: 'short' | 'standard' | 'long' | 'unlimited';
    /** @description The current tick decided with the active and the candidate configuration. */
    PreviewNow: {
      candidate: components['schemas']['DecisionRecord'];
      current: components['schemas']['DecisionRecord'];
      delta_setpoint: number | null;
    };
    /**
     * @description ``POST config/preview``: the validation, and for a valid candidate *now* and the open loop.
     *
     *     ``now`` is ``null`` without a control loop.
     */
    PreviewResult: {
      effective: {
        [key: string]: unknown;
      };
      errors: components['schemas']['ValidationIssue'][];
      now?: components['schemas']['PreviewNow'] | null;
      open_loop_run?: components['schemas']['OpenLoopRun'];
      valid: boolean;
      warnings: components['schemas']['ValidationIssue'][];
    };
    /** @description One one-shot action: its command, the report that verifies it, whether it is possible. */
    PumpActionInfo: {
      available: boolean;
      command: string;
      done: number | string;
      /** @enum {string} */
      id: 'force_defrost' | 'error_reset';
      last: components['schemas']['PumpWrite'] | null;
      refusal: components['schemas']['PumpActionRefusal'] | null;
      signal: string;
      timeout_s: number;
    };
    /** @description Why a one-shot action cannot be requested now (a refusal code and its message). */
    PumpActionRefusal: {
      code: string;
      message: string;
    };
    /** @description Lifetime counters of the heat pump summed over the ``daily`` table. */
    PumpLifetime: {
      days: number;
      defrosts: number;
      first_day: string | null;
      last_day: string | null;
      max_compressor_hz: number | null;
      max_compressor_hz_day: string | null;
      run_hours: number;
      starts: number;
    };
    /** @enum {string} */
    PumpPowerName: 'on' | 'off_ovenbird' | 'off_panel' | 'unknown';
    /** @description The model profile matched by ``Heat_Pump_Model``. */
    PumpProfileInfo: {
      name: string;
      source: string;
    };
    /**
     * @description One row of the pump settings; only the writable rows carry the write keys.
     *
     *     A pro setting carries ``"pro": true``; it is writable only in pro mode.
     */
    PumpSetting: {
      /** @enum {string} */
      access: 'read' | 'write';
      age: number | null;
      command?: string;
      fresh: boolean;
      id: string;
      label: string | null;
      last_write?: components['schemas']['PumpWrite'] | null;
      max?: number;
      min?: number;
      owner: components['schemas']['OwnerName'];
      pro?: boolean;
      signal: string;
      supported: boolean;
      unit: string | null;
      value: number | string | boolean | null;
    };
    /** @description ``GET pump/settings``: writability, the model and its profile, pro mode, rows, actions. */
    PumpSettingsPage: {
      actions: components['schemas']['PumpActionInfo'][];
      model: number | string | boolean | null;
      pro: boolean;
      profile: components['schemas']['PumpProfileInfo'] | null;
      refusals: string[];
      settings: components['schemas']['PumpSetting'][];
      writable: boolean;
    };
    /** @description The pump's own settings, captured at go-live or by hand. */
    PumpSnapshot: {
      age_s: number | null;
      by: string | null;
      complete: boolean;
      facts: {
        [key: string]: number | string | boolean | null;
      };
      items: components['schemas']['SnapshotItem'][];
      origin: string;
      outside_c: number | null;
      own_values_possible: boolean;
      previous_mode: string | null;
      register: string | null;
      released_at: string | null;
      stale: boolean | null;
      stale_after_s: number | null;
      taken_at: string;
    };
    /** @description The last operator write of a setting and how it ended. */
    PumpWrite: {
      at: string;
      by: string;
      from: number | null;
      status: string | null;
      to: number | null;
    };
    /** @description ``202`` of ``POST pump/settings/{id}`` and ``POST pump/actions/{id}``: the queued event. */
    PumpWriteResult: {
      command: components['schemas']['CommandEvent'];
    };
    /** @description The tick's instant on both clock axes. */
    RecordInstant: {
      monotonic: number;
      wall: string;
    };
    /** @description The hold an operator released. */
    ReleasedHold: {
      incident: number;
      latched: boolean;
      reason: string;
      until: string | null;
    };
    /** @description ``POST control/release-hold``: the released hold and what still holds. */
    ReleaseHoldResult: {
      by: string;
      control: components['schemas']['ControlStatus'];
      hold: string | null;
      released: components['schemas']['ReleasedHold'];
      safety_hold: string[];
    };
    /** @description One pump value a release restores. */
    ReleaseItem: {
      at: string | null;
      before: number | string | boolean | null;
      clamped: string | null;
      detail: string | null;
      kind: string;
      ok: boolean;
      signal: string;
      snapshot: number | string | boolean | null;
      status: components['schemas']['ReleaseItemStatusName'];
      target: number | string | boolean | null;
      waited_for: string | null;
    };
    /** @enum {string} */
    ReleaseItemStatusName:
      | 'pending'
      | 'queued'
      | 'sent'
      | 'retry'
      | 'verified'
      | 'unchanged'
      | 'not_managed'
      | 'planned'
      | 'missing'
      | 'refused'
      | 'failed'
      | 'dropped'
      | 'timeout'
      | 'changed';
    /** @enum {string} */
    ReleaseOutcomeName: 'running' | 'ok' | 'incomplete' | 'interrupted';
    /** @description A release of control to the pump, or a rehearsal of it. */
    ReleaseRun: {
      by: string | null;
      done: boolean;
      dry: boolean;
      duration_s: number | null;
      finished_at: string | null;
      interrupted: boolean;
      items: components['schemas']['ReleaseItem'][];
      outcome: components['schemas']['ReleaseOutcomeName'];
      outside_c: number | null;
      paused_before: boolean;
      reason: string | null;
      rehearsal: boolean;
      snapshot_age_s: number | null;
      snapshot_origin: string | null;
      snapshot_taken_at: string | null;
      started_at: string;
      within_limit: boolean | null;
    };
    /** @description ``POST control/release``: the started release (``202`` while it runs). */
    ReleaseStarted: {
      control: components['schemas']['ControlStatus'];
      release: components['schemas']['ReleaseRun'];
    };
    /** @description ``GET control/release``: the running or last release and the last rehearsals. */
    ReleaseState: {
      last_dry_rehearsal: components['schemas']['ReleaseRun'] | null;
      last_rehearsal: components['schemas']['ReleaseRun'] | null;
      release: components['schemas']['ReleaseRun'] | null;
      timeout_s: number | null;
    };
    /** @description The configuration a replay ran with: the active one, a stored version or a draft. */
    ReplayConfig: {
      changes?: {
        [key: string]: unknown;
      };
      kind: components['schemas']['ReplayKindName'];
      version: number | null;
    };
    /** @description ``GET replay/coverage``: where stored decisions exist, per day and version. */
    ReplayCoverage: {
      days: components['schemas']['CoverageDay'][];
      from: string;
      interval_s: number;
      max_days: number;
      newest: string | null;
      oldest: string | null;
      retention_days: number;
      timezone: string;
      to: string;
      versions: components['schemas']['CoverageVersion'][];
    };
    /** @description Writes of one local day: replayed, recorded setpoint changes and commands sent. */
    ReplayDay: {
      changes_recorded: number;
      date: string;
      from: string;
      sent_recorded: number;
      to: string;
      writes: number;
    };
    /** @description A run of minutes with the replayed setpoint away from the pump's target. */
    ReplayEpisode: {
      end: string;
      ended_by: components['schemas']['EpisodeEndName'];
      max_abs_k: number;
      max_diff_k: number;
      minutes: number;
      mode: string | null;
      ovenbird_c: number | null;
      pump_c: number | null;
      reason: string | null;
      reason_at_max: string | null;
      recorded_c: number | null;
      start: string;
      writer: string | null;
    };
    /**
     * @description Whether replaying each tick with its own version reproduced every recorded setpoint.
     *
     *     ``ok`` is ``null`` when no tick could be compared.
     */
    ReplayIdentity: {
      first_mismatch: string | null;
      mismatches: number;
      ok: boolean | null;
      ticks: number;
      unknown: number;
      versions: components['schemas']['VersionIdentityModel'][];
    };
    /** @description ``POST replay`` and ``GET replay/{id}``: a replay job and, when done, its result. */
    ReplayJob: {
      config: components['schemas']['ReplayConfig'];
      error: string | null;
      finished_at: string | null;
      from: string;
      id: string;
      phase: string;
      progress: number;
      result: components['schemas']['ReplayResult'] | null;
      started_at: string;
      state: components['schemas']['ReplayStateName'];
      to: string;
    };
    /** @enum {string} */
    ReplayKindName: 'active' | 'version' | 'draft';
    /** @description A finished replay (open loop: no comfort or energy claim follows from it). */
    ReplayResult: {
      config: components['schemas']['ReplayConfig'];
      days: components['schemas']['ReplayDay'][];
      episodes: components['schemas']['ReplayEpisode'][];
      episodes_total: number;
      from: string;
      identity: components['schemas']['ReplayIdentity'];
      limitations: string[];
      open_loop: boolean;
      run_s: number;
      series: components['schemas']['ReplaySeries'];
      signal: string;
      skipped: number;
      step: number;
      summary: components['schemas']['ReplaySummary'];
      threshold_k: number;
      ticks: number;
      timezone: string;
      to: string;
    };
    /** @description The recorded, replayed and pump setpoints per step (the last value of each step). */
    ReplaySeries: {
      at: string[];
      pump: (number | null)[];
      recorded: (number | null)[];
      replayed: (number | null)[];
    };
    /** @enum {string} */
    ReplayStateName: 'running' | 'done' | 'failed' | 'cancelled';
    /** @description What the chosen configuration would have done, against the pump and the recording. */
    ReplaySummary: {
      above_pump_min: number;
      above_recorded_min: number;
      below_pump_min: number;
      below_recorded_min: number;
      bias_k: number | null;
      binding: {
        [key: string]: number;
      };
      budget: number;
      budget_use: number | null;
      changes_pump: number;
      changes_recorded: number;
      changes_replayed: number;
      compared_minutes: number;
      coverage: number;
      days_over_budget: number;
      differs_recorded_min: number;
      episodes: number;
      gap_minutes: number;
      hours_over: number;
      ladder: {
        [key: string]: number;
      };
      longest_episode_min: number;
      max_abs_k: number | null;
      max_writes_day: number;
      mean_abs_k: number | null;
      mean_diff_recorded_k: number;
      minutes: number;
      reason: {
        [key: string]: number;
      };
      sent_recorded: number;
      share_feedback_limited: number;
      share_safety_clamped: number;
      writes: number;
      writes_per_day: number;
    };
    /** @description ``POST config/reset-ack``: the mode and the configuration after the acknowledgement. */
    ResetAckResult: {
      config: components['schemas']['ConfigDoc'];
      mode: components['schemas']['ConfigMode'];
    };
    /** @enum {string} */
    ResolutionId: 'raw' | '60' | '900' | '3600' | 'journal' | 'forecast';
    /** @description One simple retention choice: its settings and the size it would come to. */
    RetentionPreset: {
      growth_bytes_per_year: number | null;
      id: components['schemas']['PresetName'];
      projected_bytes: number | null;
      values: {
        [key: string]: number;
      };
    };
    /** @enum {string} */
    RoleName: 'read' | 'operate' | 'admin';
    /** @enum {string} */
    RoomSourceName: 'measured' | 'comfort';
    /** @description The room input: profile, held and alive ages, link. */
    RoomStatus: {
      alive_by: string | null;
      alive_s: number | null;
      authority: number | null;
      crosscheck: string | null;
      fresh: boolean;
      held_s: number | null;
      link_up: boolean | null;
      liveness: string[];
      max_age_s: number | null;
      plausible: boolean | null;
      profile: string;
      report_interval_s: number | null;
      signal: string;
      silence_limit_s: number | null;
      step_k: number | null;
      value: number | null;
    };
    /** @description A histogram bin of run lengths (``to_min`` ``null`` for the last, open bin). */
    RunBin: {
      from_min: number;
      runs: number;
      to_min: number | null;
    };
    /** @description The run statistics of one local day. */
    RunDay: {
      censored: number;
      date: string;
      from: string;
      histogram: components['schemas']['RunBin'][];
      longest_min: number | null;
      mean_min: number | null;
      median_min: number | null;
      min_off_min: number | null;
      partial: boolean;
      runs: number;
      short_runs: number;
      short_share: number | null;
      to: string;
    };
    /** @description Compressor run statistics of a span. */
    RunStats: {
      censored: number;
      histogram: components['schemas']['RunBin'][];
      longest_min: number | null;
      mean_min: number | null;
      median_min: number | null;
      min_off_min: number | null;
      runs: number;
      short_runs: number;
      short_share: number | null;
    };
    /** @description The safety monitor: overall level and every monitor. */
    Safety: {
      interval_s: number;
      level: string;
      monitors: components['schemas']['Monitor'][];
    };
    /** @description The safety net: the envelope rule, the band now and the hard limits. */
    SafetyNet: {
      envelope_above_k: number;
      envelope_below_k: number;
      envelope_now: components['schemas']['EnvelopeBand'] | null;
      envelope_rule: components['schemas']['EnvelopeRule'];
      max_supply_c: number;
      min_setpoint_c: number;
      ovenbird_corrections: components['schemas']['EnvelopeCorrections'] | null;
      rule_text: string | null;
    };
    /** @enum {string} */
    ScheduleActionName:
      | 'room_comfort'
      | 'room_setback'
      | 'room_target'
      | 'quiet'
      | 'pump_power'
      | 'stove_detection'
      | 'summer_switch'
      | 'day_shift';
    /** @description The entry in effect for one slot: since when, and why a room entry has no effect. */
    ScheduleActive: {
      action: components['schemas']['ScheduleActionName'];
      conditional: boolean;
      entry_id: number;
      paused: components['schemas']['SchedulePauseName'] | null;
      since: string;
      slot: components['schemas']['ScheduleSlotName'];
      target_c: number | null;
      value: number | null;
    };
    /** @description A coming change of the time schedule (``at`` UTC, ``local`` the zone's clock time). */
    ScheduleChange: {
      action: components['schemas']['ScheduleActionName'];
      at: string;
      conditional: boolean;
      entry_id: number;
      local: string;
      slot: components['schemas']['ScheduleSlotName'];
      target_c: number | null;
      value: number | null;
    };
    /** @enum {string} */
    SchedulePauseName: 'stove' | 'summer' | 'room_target';
    /** @description The time schedule's changes over the coming days (``GET control/schedule/preview``). */
    SchedulePreview: {
      changes: components['schemas']['ScheduleChange'][];
      from: string;
      timezone: string | null;
      to: string;
    };
    /** @enum {string} */
    ScheduleSlotName: 'room' | 'quiet' | 'power' | 'stove' | 'summer' | 'day_shift';
    /** @description The time schedule: settings, the entries in effect and the next change. */
    ScheduleStatus: {
      active: components['schemas']['ScheduleActive'][];
      enabled: boolean;
      next: components['schemas']['ScheduleChange'] | null;
      power: boolean;
      setback_k: number | null;
      timezone: string | null;
    };
    /** @description A settings group and its fields, in display order. */
    SchemaGroup: {
      fields: string[];
      id: string;
    };
    /**
     * @description The cumulative degree days and heat of one season.
     *
     *     ``points`` are ``[day of the season, cumulative degree days, cumulative heat kWh]``.
     */
    SeasonCurve: {
      has_heat: boolean;
      id: string;
      label: string;
      points: number[][];
    };
    ServerMessage:
      | components['schemas']['SnapshotMessage']
      | components['schemas']['HealthMessage']
      | components['schemas']['DecisionMessage']
      | components['schemas']['ConfigMessage'];
    /** @enum {string} */
    SetName: 'set' | 'unset';
    /** @enum {string} */
    SeverityName: 'info' | 'warning' | 'critical';
    /** @description One signal of the snapshot: value, provenance and freshness. */
    Signal: {
      age: number | null;
      alive_by: string | null;
      fresh: boolean;
      held: number | null;
      label: string | null;
      max_age: number;
      reason: string | null;
      retained: boolean;
      source: components['schemas']['SourceName'];
      source_unit?: string | null;
      unit: string | null;
      value: number | string | boolean | null;
    };
    /**
     * @description A signal the room, liveness or cross-check picker offers.
     *
     *     Home Assistant candidates also carry their entity id and, when Home Assistant's
     *     registry could be read, the area name and the device id (the liveness picker
     *     lists the room sensor's own device first). ``pump_mirror`` is true for a Home
     *     Assistant entity on a device whose entities copy the heat pump's HeishaMon values;
     *     the pickers list those apart.
     */
    SignalCandidate: {
      area?: string | null;
      device_id?: string | null;
      entity_id?: string | null;
      held_s: number | null;
      name: string | null;
      pump_mirror: boolean;
      signal: string;
      source: components['schemas']['SourceName'];
      unit: string | null;
      value: number | null;
    };
    /** @enum {string} */
    SignalKindName: 'number' | 'enum' | 'bool' | 'text';
    /** @description The stored range of one signal at one resolution (``step`` 0 is raw). */
    SignalRange: {
      first: string;
      last: string;
      points: number;
      step: number;
    };
    /** @description ``GET snapshot``: every signal, the derived values and the defrost at one instant. */
    Snapshot: {
      at: string;
      defrost: components['schemas']['DefrostState'];
      derived: {
        [key: string]: components['schemas']['Derived'];
      };
      heishamon: components['schemas']['HeishamonLink'];
      links: {
        [key: string]: boolean;
      };
      signals: {
        [key: string]: components['schemas']['Signal'];
      };
    };
    /** @description A pump value the snapshot holds. */
    SnapshotItem: {
      kind: string;
      signal: string;
      value: number | string | boolean | null;
    };
    /** @description The latest snapshot (at most once per snapshot interval). */
    SnapshotMessage: {
      data: components['schemas']['Snapshot'];
      /**
       * @description discriminator enum property added by openapi-typescript
       * @enum {string}
       */
      type: 'snapshot';
    };
    /** @description ``GET`` and ``POST control/snapshot``: the snapshot and whether one can be captured. */
    SnapshotState: {
      armed: boolean;
      can_capture: boolean;
      capture_refusal: components['schemas']['CaptureRefusalName'] | null;
      publishing: boolean;
      snapshot: components['schemas']['PumpSnapshot'] | null;
    };
    /** @enum {string} */
    SourceName: 'heishamon' | 'ha' | 'mqtt' | 'provider';
    /** @enum {string} */
    StepName: 'raw' | '60' | '900' | '3600';
    /** @description A series at a fixed step (seconds). */
    SteppedSeries: {
      points: components['schemas']['WeatherPoint'][];
      step: number;
    };
    /** @description Sizes in bytes of the files in the data directory and its free space. */
    StorageFiles: {
      database: number;
      free: number | null;
      snapshot: number | null;
      wal: number;
    };
    /** @description What one resolution holds and what it costs per day. */
    StorageResolution: {
      bytes: number | null;
      bytes_per_day: number | null;
      id: components['schemas']['ResolutionId'];
      newest: string | null;
      oldest: string | null;
      retention_days: number | null;
      rows: number;
    };
    /** @description One table or index of ``history.db``. */
    StorageTable: {
      bytes: number;
      name: string;
      rows: number | null;
    };
    /** @description One signal with history: id, unit, kind and its range per resolution. */
    StoredSignal: {
      id: string;
      kind: components['schemas']['SignalKindName'];
      resolutions: components['schemas']['SignalRange'][];
      unit: string | null;
    };
    /** @description A manual wood-stove request. */
    StoveRequest: {
      actor: string;
      at: string;
      on: boolean;
      until: string | null;
    };
    /** @description ``POST control/stove``: the accepted request and wood-stove mode. */
    StoveResult: {
      request: components['schemas']['StoveRequest'];
      stove: components['schemas']['StoveStatus'];
    };
    /** @enum {string} */
    StoveSourceName: 'auto' | 'manual';
    /** @description Wood-stove mode: configuration, state and the request. */
    StoveStatus: {
      active: boolean;
      auto: boolean;
      backoff_k: number | null;
      blocked: boolean;
      enabled: boolean;
      enter_c: number | null;
      entry_c: number | null;
      exit_c: number | null;
      integral_k: number | null;
      level_blocked: boolean;
      reentry_wait: boolean;
      reference_c: number | null;
      request: components['schemas']['StoveRequest'] | null;
      since: string | null;
      source: components['schemas']['StoveSourceName'] | null;
      trigger: components['schemas']['StoveTriggerName'] | null;
    };
    /** @enum {string} */
    StoveTriggerName: 'level' | 'rise' | 'manual' | 'handover';
    /** @enum {string} */
    StreamFormat: 'csv' | 'ndjson';
    /** @description The summer switch: settings, the slow outside mean and whether heating is off. */
    SummerStatus: {
      active: boolean;
      enabled: boolean;
      mean_c: number | null;
      mean_tau_s: number | null;
      off_c: number | null;
      on_c: number | null;
      warming_up: boolean;
    };
    /** @description ``GET system/about``: version, uptime, connections and the control state. */
    SystemAbout: {
      admin_password_short: boolean;
      api_version: number;
      clock_speed: number;
      connections: components['schemas']['Connections'];
      control: components['schemas']['AboutControl'] | null;
      control_interval_s: number;
      failing_components: {
        [key: string]: unknown;
      };
      previous_start: string | null;
      restored_state: boolean | null;
      safety_net: components['schemas']['SafetyNet'] | null;
      service_starts: number | null;
      service_time: string;
      setpoint_register: string;
      simulation: boolean;
      started_at: string;
      timezone: string;
      uptime_s: number;
      version: string;
    };
    /** @description ``GET system/access``: the login, the tokens, the publish gates and the API paths. */
    SystemAccess: {
      api: components['schemas']['AccessApi'];
      caller: components['schemas']['AccessCaller'];
      env_tokens: components['schemas']['AccessEnvTokens'];
      gates: components['schemas']['AccessGates'];
      login: components['schemas']['AccessLogin'];
    };
    /** @description ``GET system/heishamon``: the board's health and the pump's lifetime counters. */
    SystemHeishamon: {
      board: components['schemas']['BoardHealth'];
      lifetime: components['schemas']['PumpLifetime'];
    };
    /** @description ``GET system/heishamon/settings``: the board's own on/off options, read-only. */
    SystemHeishamonSettings: {
      configured: boolean;
      error: ('timeout' | 'unreachable' | 'too_large' | 'bad_response') | null;
      host: string | null;
      ok: boolean;
      options: {
        [key: string]: boolean;
      };
    };
    /** @description One named contribution to the water setpoint. */
    Term: {
      name: string;
      note: string;
      raw: number;
      unit: string;
      value: number;
    };
    /** @enum {string} */
    TierName: 'basic' | 'advanced' | 'expert';
    /** @description One item of the go-live checklist; ``evidence`` differs per item. */
    TrialCheck: {
      evidence: {
        [key: string]: unknown;
      };
      id: string;
      message: string;
      phase: components['schemas']['CheckPhaseName'];
      status: components['schemas']['CheckStatusName'];
    };
    /** @description A cut-over criterion: the trial against the baseline. */
    TrialCriterion: {
      baseline: number | null;
      delta: number | null;
      id: string;
      limit: number | null;
      status: components['schemas']['CriterionStatusName'];
      trial: number | null;
    };
    /** @description One period's figures: room, outside, runs and writes. */
    TrialPeriod: {
      days: number;
      from: string;
      outside_mean_c: number | null;
      pump_errors: number | null;
      room_hours: number | null;
      room_mean_c: number | null;
      room_min_c: number | null;
      runs: components['schemas']['RunStats'] | null;
      setpoint_changes_per_day: number | null;
      to: string;
      writes: number | null;
      writes_per_day: number | null;
    };
    /** @enum {string} */
    TrialStateName: 'no_trial' | 'running' | 'ended_early' | 'complete' | 'not_a_trial';
    /** @description ``GET trial/status``: the go-live checklist and the trial summary. */
    TrialStatus: {
      at: string;
      checklist: components['schemas']['TrialCheck'][];
      configured_mode: components['schemas']['ModeName'] | null;
      counts: components['schemas']['CheckCounts'];
      groups: components['schemas']['CheckGroups'];
      mode: components['schemas']['ModeName'] | null;
      not_ready: components['schemas']['NotReady'][];
      ready: boolean;
      ready_for_cutover: boolean;
      summary: components['schemas']['TrialSummary'] | null;
    };
    /** @description The trial against the baseline, the trial's state and length. */
    TrialSummary: {
      baseline: components['schemas']['TrialPeriod'];
      criteria: components['schemas']['TrialCriterion'][];
      criteria_met: boolean;
      days: number;
      met: boolean;
      min_days: number;
      /** @enum {string} */
      source: 'go_live' | 'default' | 'query';
      state: components['schemas']['TrialStateName'];
      trial: components['schemas']['TrialPeriod'];
    };
    /** @description ``POST config/validate``: errors, warnings and the changed fields' effective values. */
    ValidateResult: {
      effective: {
        [key: string]: unknown;
      };
      errors: components['schemas']['ValidationIssue'][];
      valid: boolean;
      warnings: components['schemas']['ValidationIssue'][];
    };
    ValidationError: {
      ctx?: Record<string, never>;
      input?: unknown;
      loc: (string | number)[];
      msg: string;
      type: string;
    };
    /** @description An error or warning of a configuration change. */
    ValidationIssue: {
      code: string;
      field: string | null;
      message: string;
      params: {
        [key: string]: unknown;
      };
    };
    /** @enum {string} */
    ValueSourceName: 'env' | 'file' | 'store' | 'preset' | 'default';
    /** @description A field's stored value before and after a version (absent is ``null``). */
    VersionChange: {
      field: string;
      from: unknown;
      to: unknown;
    };
    /** @description The identity check of one configuration version. */
    VersionIdentityModel: {
      first_mismatch: string | null;
      mismatches: number;
      ticks: number;
      version: number | null;
    };
    /** @enum {string} */
    ViaName: 'ingress' | 'basic' | 'token' | 'key' | 'ticket' | 'anonymous' | 'open';
    /** @description The stored weather archive: switched on, its days and whether it has normals. */
    WeatherArchiveState: {
      days: number;
      enabled: boolean;
      first: string | null;
      last: string | null;
      normals: boolean;
    };
    /** @description Heat production in one 2 K bin of the daily outside mean. */
    WeatherBinRow: {
      cop: number | null;
      days: number;
      electric_w: number | null;
      few_days: boolean;
      from_c: number;
      heat_w: number;
      to_c: number;
    };
    /** @description The forecast location (rounded to 0.01°) and where it came from. */
    WeatherLocation: {
      latitude: number;
      longitude: number;
      source: string;
    };
    /** @description The outside temperature now: measured, filtered, forecast, and the curve's water. */
    WeatherNow: {
      curve_c: number | null;
      filtered_c: number | null;
      forecast_c: number | null;
      measured_c: number | null;
    };
    /** @description ``GET weather`` while no forecast is fetched. */
    WeatherOff: {
      /** @constant */
      enabled: false;
      location: components['schemas']['WeatherLocation'] | null;
      provider: string;
      reason: string | null;
    };
    /** @description ``GET weather`` while forecasts are fetched. */
    WeatherOn: {
      age: number | null;
      curve_outlook: components['schemas']['CurveOutlook'];
      /** @constant */
      enabled: true;
      error: components['schemas']['ForecastError'];
      filtered: components['schemas']['SteppedSeries'];
      forecast: components['schemas']['ForecastSeries'];
      forecast_past: components['schemas']['PastForecast'];
      issued: string | null;
      location: components['schemas']['WeatherLocation'] | null;
      measured: components['schemas']['SteppedSeries'];
      now: components['schemas']['WeatherNow'];
      provider: string;
      stale: boolean;
    };
    WeatherPoint: [string, number | null];
    WeatherReport: components['schemas']['WeatherOff'] | components['schemas']['WeatherOn'];
  };
  responses: never;
  parameters: never;
  requestBodies: never;
  headers: never;
  pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
  alarms_api_v1_alarms_get: {
    parameters: {
      query?: {
        format?: components['schemas']['Format'];
        from?: string | null;
        limit?: number;
        to?: string | null;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['AlarmsPage'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  archive_status_api_v1_archive_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ArchiveStatus'];
        };
      };
    };
  };
  delete_archive_api_v1_archive_delete_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ArchiveDeleteResult'];
        };
      };
    };
  };
  download_month_api_v1_archive_months__month__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        month: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': unknown;
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  download_season_api_v1_archive_seasons__season__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        season: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': unknown;
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  download_year_api_v1_archive_years__year__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        year: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': unknown;
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  audit_events_api_v1_audit_get: {
    parameters: {
      query?: {
        format?: components['schemas']['Format'];
        from?: string | null;
        limit?: number;
        to?: string | null;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['AuditPage'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  list_keys_api_v1_auth_keys_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ApiKeyList'];
        };
      };
    };
  };
  create_key_api_v1_auth_keys_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ApiKeyCreated'];
        };
      };
    };
  };
  revoke_key_api_v1_auth_keys__key_id__delete: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        key_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ApiKeyRevoked'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  auth_me_api_v1_auth_me_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['AuthMe'];
        };
      };
    };
  };
  commands_api_v1_commands_get: {
    parameters: {
      query?: {
        format?: components['schemas']['Format'];
        from?: string | null;
        limit?: number;
        to?: string | null;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['CommandsPage'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  current_api_v1_config_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ConfigDoc'];
        };
      };
    };
  };
  apply_api_v1_config_put: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ApplyResult'];
        };
      };
    };
  };
  export_api_v1_config_export_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ConfigExport'];
        };
      };
    };
  };
  ha_connection_api_v1_config_ha_put: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HaConnectionResult'];
        };
      };
    };
  };
  ha_test_api_v1_config_ha_test_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HaTestResult'];
        };
      };
    };
  };
  mqtt_status_api_v1_config_mqtt_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['MqttStatus'];
        };
      };
    };
  };
  mqtt_connection_api_v1_config_mqtt_put: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['MqttConnectionResult'];
        };
      };
    };
  };
  mqtt_test_api_v1_config_mqtt_test_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['MqttTestResult'];
        };
      };
    };
  };
  notify_connection_api_v1_config_notify_put: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['NotifyConnectionResult'];
        };
      };
    };
  };
  preview_api_v1_config_preview_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['PreviewResult'];
        };
      };
    };
  };
  reset_ack_api_v1_config_reset_ack_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ResetAckResult'];
        };
      };
    };
  };
  rollback_api_v1_config_rollback_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ApplyResult'];
        };
      };
    };
  };
  schema_api_v1_config_schema_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ConfigSchema'];
        };
      };
    };
  };
  signal_candidates_api_v1_config_signals_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ConfigSignals'];
        };
      };
    };
  };
  validate_api_v1_config_validate_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ValidateResult'];
        };
      };
    };
  };
  versions_api_v1_config_versions_get: {
    parameters: {
      query?: {
        limit?: number;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ConfigVersions'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  version_api_v1_config_versions__number__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        number: number;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ConfigVersion'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  away_get_api_v1_control_away_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['AwayStatus'];
        };
      };
    };
  };
  away_put_api_v1_control_away_put: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['AwayResult'];
        };
      };
    };
  };
  away_delete_api_v1_control_away_delete: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['AwayResult'];
        };
      };
    };
  };
  boost_get_api_v1_control_boost_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['BoostStatus'];
        };
      };
    };
  };
  boost_post_api_v1_control_boost_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['BoostResult'];
        };
      };
    };
  };
  boost_delete_api_v1_control_boost_delete: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['BoostResult'];
        };
      };
    };
  };
  dayshift_api_v1_control_dayshift_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['DayShift'];
        };
      };
    };
  };
  features_api_v1_control_features_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['Features'];
        };
      };
    };
  };
  approve_api_v1_control_house_curve_approve_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HouseCurveActive'];
        };
      };
    };
  };
  refit_api_v1_control_house_curve_refit_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      202: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HouseCurveRefit'];
        };
      };
    };
  };
  rollback_api_v1_control_house_curve_rollback_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HouseCurveActive'];
        };
      };
    };
  };
  pause_api_v1_control_pause_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ModeChange'];
        };
      };
    };
  };
  release_status_api_v1_control_release_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ReleaseState'];
        };
      };
    };
  };
  release_api_v1_control_release_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ReleaseStarted'];
        };
      };
      /** @description The release runs. */
      202: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ReleaseStarted'];
        };
      };
    };
  };
  release_hold_api_v1_control_release_hold_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ReleaseHoldResult'];
        };
      };
    };
  };
  resume_api_v1_control_resume_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ModeChange'];
        };
      };
    };
  };
  schedule_preview_get_api_v1_control_schedule_preview_get: {
    parameters: {
      query?: {
        days?: number;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['SchedulePreview'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  snapshot_api_v1_control_snapshot_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['SnapshotState'];
        };
      };
    };
  };
  capture_api_v1_control_snapshot_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['SnapshotState'];
        };
      };
    };
  };
  stove_api_v1_control_stove_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['StoveResult'];
        };
      };
    };
  };
  decisions_api_v1_decisions_get: {
    parameters: {
      query?: {
        format?: components['schemas']['Format'];
        from?: string | null;
        limit?: number;
        to?: string | null;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['DecisionsPage'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  decisions_latest_api_v1_decisions_latest_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['DecisionsLatest'];
        };
      };
    };
  };
  decision_series_api_v1_decisions_series_get: {
    parameters: {
      query?: {
        from?: string | null;
        step?: number | null;
        to?: string | null;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['DecisionSeries'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  diagnostics_api_v1_diagnostics_get: {
    parameters: {
      query?: {
        format?: 'json' | 'zip';
        items?: number;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': unknown;
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  export_archive_api_v1_export_archive_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': unknown;
        };
      };
    };
  };
  export_capture_api_v1_export_capture_get: {
    parameters: {
      query?: {
        carry?: boolean;
        from?: string | null;
        to?: string | null;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': unknown;
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  export_journal_api_v1_export_journal__kind__get: {
    parameters: {
      query?: {
        format?: components['schemas']['StreamFormat'];
        from?: string | null;
        to?: string | null;
      };
      header?: never;
      path: {
        kind: 'decisions' | 'commands' | 'alarms' | 'forecast';
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': unknown;
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  export_series_api_v1_export_series_get: {
    parameters: {
      query?: {
        carry?: boolean;
        format?: components['schemas']['StreamFormat'];
        from?: string | null;
        layout?: components['schemas']['LayoutName'];
        signals?: string;
        step?: components['schemas']['StepName'];
        to?: string | null;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': unknown;
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  health_api_v1_health_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['Health'];
        };
      };
    };
  };
  history_api_v1_history_get: {
    parameters: {
      query: {
        format?: components['schemas']['Format'];
        from?: string | null;
        signals: string;
        step?: number | null;
        to?: string | null;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['History'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  history_compact_api_v1_history_compact_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      202: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['CompactResult'];
        };
      };
    };
  };
  history_signals_api_v1_history_signals_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HistorySignals'];
        };
      };
    };
  };
  history_storage_api_v1_history_storage_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HistoryStorage'];
        };
      };
    };
  };
  basics_api_v1_insight_basics_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['InsightBasics'];
        };
      };
    };
  };
  daily_api_v1_insight_daily_get: {
    parameters: {
      query?: {
        days?: number;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['InsightDaily'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  house_curve_get_api_v1_insight_house_curve_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HouseCurve'];
        };
      };
    };
  };
  forecast_get_api_v1_insight_house_curve_forecast_get: {
    parameters: {
      query?: {
        hours?: number;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HouseCurveForecast'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  periods_api_v1_insight_periods_get: {
    parameters: {
      query?: {
        by?: components['schemas']['Grouping'];
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['InsightPeriods'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  runs_api_v1_insight_runs_get: {
    parameters: {
      query?: {
        days?: number;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['InsightRuns'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  live_ticket_api_v1_live_ticket_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['LiveTicket'];
        };
      };
    };
  };
  notifications_api_v1_notifications_status_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['NotificationStatus'];
        };
      };
    };
  };
  notifications_test_api_v1_notifications_test_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['NotifyTestResult'];
        };
      };
    };
  };
  openapi_document_api_v1_openapi_json_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': {
            [key: string]: unknown;
          };
        };
      };
    };
  };
  act_api_v1_pump_actions__action_id__post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        action_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      202: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['PumpWriteResult'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  read_api_v1_pump_settings_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['PumpSettingsPage'];
        };
      };
    };
  };
  write_api_v1_pump_settings__setting_id__post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        setting_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      202: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['PumpWriteResult'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  start_replay_api_v1_replay_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      202: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ReplayJob'];
        };
      };
    };
  };
  replay_job_api_v1_replay__job_id__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        job_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ReplayJob'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  cancel_replay_api_v1_replay__job_id__cancel_post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        job_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ReplayJob'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  coverage_api_v1_replay_coverage_get: {
    parameters: {
      query?: {
        from?: string | null;
        to?: string | null;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ReplayCoverage'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  divergence_api_v1_shadow_divergence_get: {
    parameters: {
      query?: {
        from?: string | null;
        step?: number | null;
        threshold_k?: number;
        to?: string | null;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['Divergence'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  explain_api_v1_shadow_episodes_explain_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['ExplainResult'];
        };
      };
    };
  };
  snapshot_api_v1_snapshot_get: {
    parameters: {
      query?: {
        all?: boolean;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['Snapshot'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  about_api_v1_system_about_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['SystemAbout'];
        };
      };
    };
  };
  access_api_v1_system_access_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['SystemAccess'];
        };
      };
    };
  };
  heishamon_api_v1_system_heishamon_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['SystemHeishamon'];
        };
      };
    };
  };
  board_settings_api_v1_system_heishamon_settings_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['SystemHeishamonSettings'];
        };
      };
    };
  };
  envelope_proof_api_v1_trial_envelope_proof_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['EnvelopeProofResult'];
        };
      };
    };
  };
  trial_status_api_v1_trial_status_get: {
    parameters: {
      query?: {
        baseline_from?: string | null;
        baseline_to?: string | null;
        from?: string | null;
        to?: string | null;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['TrialStatus'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
  read_api_v1_weather_get: {
    parameters: {
      query?: {
        ahead_h?: number;
        back_h?: number;
      };
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['WeatherReport'];
        };
      };
      /** @description Validation Error */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          'application/json': components['schemas']['HTTPValidationError'];
        };
      };
    };
  };
}
