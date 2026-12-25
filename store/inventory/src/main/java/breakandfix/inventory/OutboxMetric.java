package breakandfix.inventory;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class OutboxMetric {

    private final AtomicLong waiting = new AtomicLong();
    private final Outbox outbox;

    OutboxMetric(Outbox outbox, MeterRegistry metrics) {
        this.outbox = outbox;
        Gauge.builder("outbox.waiting", waiting, AtomicLong::get)
                .description("Messages saved in the outbox that Kafka has not confirmed yet")
                .register(metrics);
    }

    // Counted on a schedule because a slow database would otherwise block Prometheus from reading any metric.
    @Scheduled(fixedDelayString = "${outbox.count-interval}")
    void count() {
        waiting.set(outbox.count());
    }
}
