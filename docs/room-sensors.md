# Room sensors

Notes on room sensors as ovenbird's room input: what they report and how to set them up.

## Sonoff SNZB-02D (Zigbee, ZHA)

The SNZB-02D is a battery Zigbee temperature and humidity sensor with a display, built on a
Silicon Labs EFR32MG22. Its stock firmware (2.3.0, `0x00002300`) samples every 5 s but only
updates the temperature when it has moved 0.2 °C or more from the last value, and truncates it to
0.1 °C: a smaller `reportable_change` is accepted and has no effect, so the history moves in
0.2 °C steps. The report intervals do work. With ZHA Toolkit you can set them while the sensor is
awake (press its button first), for example a report at least every 5 minutes:

```yaml
action: zha_toolkit.conf_report
data:
  ieee: "<sensor ieee>"
  endpoint: 1
  cluster: 1026        # 0x0402 temperature measurement
  attribute: 0
  min_interval: 30
  max_interval: 300
  reportable_change: 10
```

`zha_toolkit.conf_report_read` reads the setting back. ZHA's own reconfigure resets it to the
defaults. ZHA drops a report whose value has not changed, so Home Assistant's `last_reported`
does not move on those reports and ovenbird cannot see them. Enable the sensor's disabled RSSI
diagnostic entity and add it to `control_room_liveness_signals` (next to the humidity): it changes
on most reports and proves the sensor alive. In ovenbird, set `control_room_profile` to
`on_change` and `control_room_step_k` to `0.2`.

A community binary patch of the 2.3.0 image,
[whcrg/SNZB-02D-reporting-patch](https://github.com/whcrg/SNZB-02D-reporting-patch), lowers
the 0.2 °C threshold (to 0.10, 0.05 or 0.01 °C) and removes the truncation; humidity is
unchanged. It is unofficial, tested by its author on two devices, and going back to stock needs a
re-versioned stock image. A failed flash can need SWD recovery. ZHA installs it from a local
folder of update files, limited here to Sonoff's manufacturer id. A restart is needed:

```yaml
zha:
  zigpy_config:
    ota:
      extra_providers:
        - type: advanced
          path: /config/zigpy_ota
          manufacturer_ids:
            - 0x1286
          warning: "I understand I can *destroy* my devices by enabling OTA updates from files. Some OTA updates can be mistakenly applied to the wrong device, breaking it. I am consciously using this at my own risk."
```

The `warning` text must match zigpy's exactly. Start the update right after a button press,
because a sleeping sensor does not answer. Without the button, a temporary automation that calls
`update.install` every two minutes (mode `single`, only while the old version is installed) gets
it started at one of the sensor's wake-ups. A failed attempt stops before any data is sent. The
transfer takes about 25 minutes, and the old firmware stays until the new image is complete and
checked. After the update, set the reporting again (for example `reportable_change: 5` for
0.05 °C) and set `control_room_step_k` to match.
