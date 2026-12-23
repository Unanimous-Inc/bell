# Frame timings

`examples/frametime` animates a progress bar at 60 fps and measures every frame
end to end — clear the grid, lay the widgets out, render them, diff against the
last frame, and write the changed cells to the terminal. When the run ends it
prints the count, the mean, the percentiles, the worst frame, the bytes per
frame and the load average the box carried while it ran.

```sh
tandem build examples/frametime -o /tmp/frametime
python3 tools/ptyrun.py --cols 100 --rows 24 --out /tmp/time.json \
    --raw /tmp/time.raw --total 12 --step '1500:q' -- /tmp/frametime 180
```

## The reading is not taken yet

The measurement has not been taken. It needs a box at load 6 or below, and the
build machine carried a load average of 30 all night (other lanes compiling on
the same host). The last run, at load 29.78, printed:

```
frames=179
frame_cost mean 0.564ms  p50 0.509ms  p95 0.944ms  p99 1.311ms  max 1.758ms
bytes_per_frame mean=101.2
app_stats frames=180 meanMs=0.564 maxMs=1.758
loadavg=29.78
```

That is an upper bound on a shared box, not a number to quote: those frames
were waiting for CPU that the compilers were using. What it does show is the
shape of the thing being claimed — a frame that changes one bar and one line
writes about a hundred bytes, not a screenful, and the cost of a frame is well
under the 16 ms that a 60 fps loop has to spend.

Re-run the command above on an idle machine and replace this section with what
it prints.
