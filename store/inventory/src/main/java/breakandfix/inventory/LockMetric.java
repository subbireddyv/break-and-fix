package breakandfix.inventory;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class LockMetric {

    private final AtomicLong waiting = new AtomicLong();
    private final JdbcClient jdbc;

    LockMetric(JdbcClient jdbc, MeterRegistry metrics) {
        this.jdbc = jdbc;
        Gauge.builder("database.sessions.waiting.for.lock", waiting, AtomicLong::get)
                .description("Database sessions of this service that wait for a lock")
                .register(metrics);
    }

    // Counted on a schedule because a slow database would otherwise block Prometheus from reading any metric.
    @Scheduled(fixedDelayString = "${lock.count-interval}")
    void count() {
        waiting.set(jdbc.sql("SELECT count(*) FROM pg_stat_activity WHERE usename = current_user AND wait_event_type = 'Lock'")
                .query(Long.class)
                .single());
    }
}
