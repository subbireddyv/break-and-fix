package breakandfix.orders;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import org.springframework.boot.actuate.endpoint.annotation.DeleteOperation;
import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.boot.actuate.endpoint.annotation.WriteOperation;
import org.springframework.stereotype.Component;

/** Fills most of the heap and keeps creating objects for a while. Reachable only on the internal port. */
@Component
@Endpoint(id = "memory")
class MemoryEndpoint {

    private static final int MAX_SECONDS = 600;
    // The rest stays free, so that the service can always finish its own work.
    private static final double FILLED_SHARE = 0.9;
    private static final int THREADS = 4;
    private static final int ENTRIES_PER_BLOCK = 10_000;
    // 24 bytes for an entry and 4 for the reference to it.
    private static final int BYTES_PER_BLOCK = ENTRIES_PER_BLOCK * 28;

    /** Points to a random older one. Like in a real cache, following such references is what makes cleaning up slow. */
    private record Entry(Entry other, long number) {
    }

    private volatile long endsAt = System.nanoTime();
    private Thread worker;

    @WriteOperation
    synchronized void fill(int seconds) throws InterruptedException {
        stop();
        endsAt = System.nanoTime() + TimeUnit.SECONDS.toNanos(Math.clamp(seconds, 1, MAX_SECONDS));
        worker = Thread.ofPlatform().daemon().start(this::keepFull);
    }

    private void keepFull() {
        List<Entry[]> held = new ArrayList<>();
        // Otherwise garbage would count as used, and less would be filled.
        System.gc();
        Runtime heap = Runtime.getRuntime();
        long missing = (long) (heap.maxMemory() * FILLED_SHARE) - (heap.totalMemory() - heap.freeMemory());
        while (!isOver() && held.size() < missing / BYTES_PER_BLOCK) {
            held.add(newBlock(held));
        }
        for (int number = 1; number < THREADS; number++) {
            Thread.ofPlatform().daemon().start(this::createGarbage);
        }
        createGarbage();
        // Used after the loop, so that Java cannot free the entries earlier.
        held.clear();
    }

    private void createGarbage() {
        while (!isOver()) {
            newBlock(List.of());
        }
    }

    private static Entry[] newBlock(List<Entry[]> held) {
        ThreadLocalRandom random = ThreadLocalRandom.current();
        Entry[] block = new Entry[ENTRIES_PER_BLOCK];
        for (int number = 0; number < block.length; number++) {
            Entry other = held.isEmpty() ? null : held.get(random.nextInt(held.size()))[random.nextInt(ENTRIES_PER_BLOCK)];
            block[number] = new Entry(other, number);
        }
        return block;
    }

    private boolean isOver() {
        return System.nanoTime() - endsAt >= 0;
    }

    @ReadOperation
    boolean isFilled() {
        return !isOver();
    }

    @DeleteOperation
    synchronized void stop() throws InterruptedException {
        endsAt = System.nanoTime();
        if (worker != null) {
            worker.join();
            worker = null;
        }
    }
}
