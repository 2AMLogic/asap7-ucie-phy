"""cocotb testbench of rx_cdc_fifo at its full boundary (issue #477).

Run by verification/rx_cdc_fifo_bench.py against rtl/rx_cdc_fifo.v and against
rtl/variants/rx_cdc_fifo_wreg.v; CONFIG names which one was compiled. Every wclk
and rclk edge is driven one at a time, so either clock can be paused and no two
edges coincide. A reference model of the pointers, the two-stage synchronizers and
the eight entries predicts rvalid, rdata and overflow after every edge, so both
configurations are held to the same cycle-for-cycle behaviour. Times are simulator
units; nothing here is a rate or timing claim.
"""
import json
import os
import random

import cocotb
from cocotb.triggers import Timer

CONFIG = os.environ["CONFIG"]
W = 16
USABLE = 7  # accepted writes from reset with no reads


class Fifo:
    def __init__(self, dut):
        self.dut = dut
        self.next_word = 1  # every offered word is distinct
        self.accepted, self.rejected, self.emerged = [], [], []
        self.all = {"accepted": 0, "rejected": 0, "emerged": 0}
        self.clear()

    def clear(self):
        self.wcnt = self.rcnt = 0             # pointers, modulo 16
        self.rw1 = self.rw2 = 0               # read pointer in the write domain
        self.wr1 = self.wr2 = 0               # write pointer in the read domain
        self.mem = [None] * 8
        self.overflow = 0
        self.accepted, self.rejected, self.emerged = [], [], []

    def check_overflow(self):
        got = int(self.dut.overflow.value)
        assert got == self.overflow, f"overflow {got}, expected {self.overflow}"

    async def reset(self, gap=5):
        dut = self.dut
        dut.wclk.value = dut.rclk.value = 0
        dut.wdata.value = 0
        dut.wrst_n.value = dut.rrst_n.value = 0
        await Timer(gap, unit="ns")
        self.clear()
        self.check_overflow()
        assert int(dut.rvalid.value) == 0
        dut.wrst_n.value = dut.rrst_n.value = 1
        await Timer(gap, unit="ns")

    async def write(self, gap=1):
        """One wclk edge offering a new word; True if the model accepts it."""
        dut = self.dut
        word, self.next_word = self.next_word, self.next_word + 1
        dut.wdata.value = word
        await Timer(gap, unit="ns")
        dut.wclk.value = 1
        ok = (self.wcnt - self.rw2) % 16 != USABLE
        if ok:
            self.mem[self.wcnt % 8] = word
        else:
            self.overflow = 1
        self.rw2, self.rw1 = self.rw1, self.rcnt
        if ok:
            self.wcnt = (self.wcnt + 1) % 16
        (self.accepted if ok else self.rejected).append(word)
        self.all["accepted" if ok else "rejected"] += 1
        await Timer(1, unit="ns")
        dut.wclk.value = 0
        self.check_overflow()
        return ok

    async def read(self, gap=1):
        """One rclk edge; returns the word presented after it, or None."""
        dut = self.dut
        await Timer(gap, unit="ns")
        dut.rclk.value = 1
        valid = self.rcnt != self.wr2
        want = self.mem[self.rcnt % 8] if valid else None
        self.wr2, self.wr1 = self.wr1, self.wcnt
        if valid:
            self.rcnt = (self.rcnt + 1) % 16
        await Timer(1, unit="ns")
        dut.rclk.value = 0
        assert int(dut.rvalid.value) == int(valid), f"rvalid {int(dut.rvalid.value)}, expected {int(valid)}"
        self.check_overflow()
        if not valid:
            return None
        got = int(dut.rdata.value)
        assert got == want, f"rdata {got}, expected {want}"
        self.emerged.append(got)
        self.all["emerged"] += 1
        return got

    async def drain(self):
        for _ in range(16):
            await self.read()
        assert self.emerged == self.accepted, "accepted words did not each emerge once, in order"
        assert not set(self.emerged) & set(self.rejected), "a rejected word emerged"

    async def fill(self):
        """Write with no reads until the first rejection; the number accepted."""
        n = 0
        while await self.write():
            n += 1
            assert n <= 8, "FIFO never filled"
        return n


def note(key, value):
    path = os.environ["SUMMARY_PATH"]
    data = json.loads(open(path).read()) if os.path.exists(path) else {"config": CONFIG}
    data[key] = value
    with open(path, "w") as f:
        json.dump(data, f, sort_keys=True)


@cocotb.test()
async def config_is_the_one_named(dut):
    names = {h._name for h in dut}
    assert ("full_q" in names) == (CONFIG == "wreg"), f"{CONFIG}: compiled the other configuration"


@cocotb.test()
async def full_boundary_reject_drain_resume(dut):
    f = Fifo(dut)
    await f.reset()
    # near full: USABLE - 1 words, a long pause of both clocks, then the last one
    for _ in range(USABLE - 1):
        assert await f.write()
    assert int(dut.overflow.value) == 0
    await Timer(1000, unit="ns")
    assert await f.write() and int(dut.overflow.value) == 0
    # full: repeated rejected writes, with pauses of the forwarded clock between them
    for gap in (1, 500, 1, 1, 73, 1, 1, 1, 1, 1):
        assert not await f.write(gap)
        assert int(dut.overflow.value) == 1
    await f.drain()
    assert int(dut.overflow.value) == 1, "overflow did not stay set through the drain"
    # resumed writes after a paused wclk: the synchronizer advances only on wclk
    stale = 0
    while not await f.write():
        stale += 1
        assert stale < 8
    note("writes_rejected_after_drain_with_wclk_paused", stale)
    assert await f.fill() == USABLE - 1
    await f.drain()
    note("usable_depth", USABLE)


@cocotb.test()
async def usable_depth_and_latency(dut):
    f = Fifo(dut)
    await f.reset()
    assert await f.fill() == USABLE
    await f.reset()
    # read latency: rclk edges from the accepting wclk edge to rvalid
    assert await f.write()
    edges = 1
    while await f.read() is None:
        edges += 1
        assert edges < 8
    note("read_latency_rclk_edges", edges)
    # write-side release latency: wclk edges from one read of a full FIFO to an accept
    await f.reset()
    await f.fill()
    while await f.read() is None:
        pass
    edges = 1
    while not await f.write():
        edges += 1
        assert edges < 8
    note("release_latency_wclk_edges", edges)


@cocotb.test()
async def near_full_simultaneous_traffic_and_wrap(dut):
    f = Fifo(dut)
    await f.reset()
    for start in range(USABLE + 1):  # every occupancy, then alternate one write and one read
        await f.reset()
        for _ in range(start):
            await f.write()
        for _ in range(40):
            await f.write()
            await f.read()
        await f.drain()
    await f.reset()
    for _ in range(40):  # fill, overflow and drain; 40 rounds wrap the pointers many times
        await f.fill()
        await f.write()
        await f.drain()
    assert f.wcnt == f.rcnt and len(f.accepted) > 16 * 8


@cocotb.test()
async def reset_clears_overflow_and_drops_contents(dut):
    f = Fifo(dut)
    await f.reset()
    await f.fill()
    # the read reset alone does not clear the write-domain flag
    dut.rrst_n.value = 0
    await Timer(20, unit="ns")
    assert int(dut.overflow.value) == 1
    await f.reset()  # reset with a full FIFO: nothing of it may emerge
    for _ in range(12):
        assert await f.read() is None
    assert await f.fill() == USABLE
    await f.drain()
    for depth in range(1, USABLE + 1):  # reset at every occupancy and pointer phase
        for _ in range(depth):
            await f.write()
        await f.read()
        await f.reset()
        assert await f.fill() == USABLE
        await f.drain()


@cocotb.test()
async def asynchronous_random_clocks(dut):
    f = Fifo(dut)
    rng = random.Random(int(os.environ["SEED"]))
    for _ in range(60):
        await f.reset()
        p_write = rng.choice((0.2, 0.45, 0.55, 0.8))
        for _ in range(400):
            gap = rng.choice((1, 2, 3, 7, 101 if rng.random() < 0.05 else 1))
            if rng.random() < p_write:
                await f.write(gap)
            else:
                await f.read(gap)
        await f.drain()
    assert f.all["rejected"] > 100 and f.all["emerged"] > 1000
    note("random_words", f.all)
