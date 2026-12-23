# Speed with SIMULATED trips

20 trips at once on the pilot map, each posting its position once a second for 60 s and listening for events. Server and clients on one computer (Windows, 16 logical processors), so these figures include the cost of the clients. Run on 23 Dec 2026.

- start a trip (one at a time): 407 ms median, 876 ms at the 95th percentile, 876 ms worst (20 calls)
- position update: 84 ms median, 312 ms at the 95th percentile, 1762 ms worst (1200 calls)
- position updates refused or failed: 0
- operator's close: status 200, answered in 1882 ms
- trips that received the closure as an event: 20 of 20; after publishing: 2054 ms median, 2297 ms at the 95th percentile, 2297 ms worst (20 calls)
