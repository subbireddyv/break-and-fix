package breakandfix.inventory;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.TimeGauge;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.actuate.endpoint.annotation.DeleteOperation;
import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.boot.actuate.endpoint.annotation.WriteOperation;
import org.springframework.stereotype.Component;

/** The setting that can be changed while the service runs. Reachable only on the internal port. */
@Component
@Endpoint(id = "settings")
class RuntimeSettings {

    private static final int MAX_SECONDS = 600;

    record Settings(long outboxCheckMillis, boolean changed) {
    }

    private record Change(Duration interval, long endsAt) {
    }

    private final Duration defaultInterval;
    private volatile Change change;

    RuntimeSettings(@Value("${outbox.poll-interval}") Duration defaultInterval, MeterRegistry metrics) {
        this.defaultInterval = defaultInterval;
        TimeGauge.builder("outbox.check.interval", () -> outboxCheckInterval().toMillis(), TimeUnit.MILLISECONDS)
                .description("Time between two checks for saved messages that have to be sent")
                .register(metrics);
    }

    /** A change ends by itself, so that a service is never left with it when the caller is gone. */
    Duration outboxCheckInterval() {
        Change current = change;
        return current == null || System.nanoTime() - current.endsAt() >= 0 ? defaultInterval : current.interval();
    }

    boolean isOutboxCheckDue(long nanosSinceLastCheck) {
        Duration interval = outboxCheckInterval();
        return interval.equals(defaultInterval) || nanosSinceLastCheck >= interval.toNanos();
    }

    @ReadOperation
    Settings read() {
        Duration interval = outboxCheckInterval();
        return new Settings(interval.toMillis(), !interval.equals(defaultInterval));
    }

    @WriteOperation
    void write(long outboxCheckMillis, int seconds) {
        long duration = TimeUnit.SECONDS.toNanos(Math.clamp(seconds, 1, MAX_SECONDS));
        change = new Change(Duration.ofMillis(Math.max(1, outboxCheckMillis)), System.nanoTime() + duration);
    }

    @DeleteOperation
    void restoreDefaults() {
        change = null;
    }
}
