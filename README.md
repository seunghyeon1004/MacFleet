# MacFleet

**Live monitoring is read-only. File transfers are demonstrated in the offline replay only.**

A local, read-only dashboard for up to four Macs. See which hosts respond, which direct links are down and where a file could travel instead.

![Five stages of a synthetic replay from link failure to simulated recovery](assets/replay.gif)

**Try it offline.** Download [index.html](index.html) and open the saved file in a browser. Select **Link lost**, **Reroute**, **Verified**, then **Recovered**. Try **Host offline** to see how missing telemetry differs from a broken cable. No account, package installation or network connection is required for the replay.

The replay uses synthetic nodes and jobs. The verification screen quotes one measured 1 GiB SSH relay transfer, including the receiver's write and hash check. The test took 2.727 seconds. Sustained performance will vary. Direct recovery is simulated.

## Run the live monitor

On macOS with Python 3.9+ available at /usr/bin/python3, place fleet.py and index.html together. From that directory run

```sh
/usr/bin/python3 fleet.py
```

Visit http://127.0.0.1:8765/ on the same Mac. The first poll takes a few seconds. Stop with Ctrl+C. No service is installed.

For multiple machines, first verify that each **trusted** SSH alias supports noninteractive login and has a verified host key. Each Mac needs the same Python prerequisite. Keep your JSON file outside the repository. For example, use this file for two machines after replacing the example alias and interface names with your own.

```json
{"hosts":["local","studio-b"],"links":[[1,"en8",2,"en9"]]}
```

```sh
/usr/bin/python3 fleet.py "$HOME/fleet-private.json"
```

Hosts are numbered in list order. Each link lists a lower host number, its interface, a higher host number and its interface. Omit links if you do not know the wiring. Use MACFLEET_SSH_CONFIG to select a trusted OpenSSH config file. SSH configuration can execute local commands, so never use a configuration from an untrusted source.

## Reading the display

- CPU, GPU and RAM are sampled on each poll. GPU availability depends on the hardware. RAM is physical memory used, including reclaimable memory.
- Codex, Claude, Blender and FFmpeg values count matching executable names. Idle processes can count. Session contents, progress and job health are not inferred.
- A failed poll marks a node offline and retains its last good timestamp until restart. Authentication and tool failures can also cause a missed poll.
- Both interfaces must report active. Unknown endpoints produce unknown links. A candidate for a failed 1–4 link prefers node 3, then node 2. The monitor does not verify reachability, move files, start jobs or modify routes.
- Polls run in parallel, with five seconds between batches. A stalled monitor clears its readings after 30 seconds.

## Privacy and distribution

Only the loopback interface serves the dashboard and aggregate status. Other local users could read these endpoints. Do not expose the server through a public proxy. No credentials, telemetry services or remote dependencies are bundled. The package uses Python's standard library, system utilities and native browser features.

Licensed under the [MIT License](LICENSE).
