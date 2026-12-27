package breakandfix.e2e;

import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import java.util.stream.IntStream;

/**
 * How long a customer waits for an answer of orders, measured from outside.
 * The response time that orders measures itself often misses the pauses in which it frees memory.
 */
final class AnswerTime {

    /** Measured on a laptop: 1 to 8 ms normally, 222 to 257 ms while orders is short of memory. */
    static final Duration SLOW = Duration.ofMillis(50);

    private static final int REQUESTS = 40;

    private AnswerTime() {
    }

    /** The middle one of many requests, so that a single slow or fast answer does not decide. */
    static Duration typical(OrdersApi orders, UUID orderId) {
        return IntStream.range(0, REQUESTS).mapToObj(number -> measureOne(orders, orderId))
                .sorted().toList().get(REQUESTS / 2);
    }

    private static Duration measureOne(OrdersApi orders, UUID orderId) {
        try {
            // Irregular, so that the requests do not keep the same rhythm as the pauses.
            Thread.sleep(ThreadLocalRandom.current().nextInt(50, 150));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
        Instant asked = Instant.now();
        OrdersApi.Response response = orders.getWithoutTrace(orderId);
        Duration waited = Duration.between(asked, Instant.now());
        if (response.status() != 200) {
            throw new AssertionError("orders answered " + response.status() + ": " + response.body());
        }
        return waited;
    }
}
