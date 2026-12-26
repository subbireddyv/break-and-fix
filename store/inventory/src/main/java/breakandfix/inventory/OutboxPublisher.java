package breakandfix.inventory;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.transport.ReceiverContext;
import java.util.concurrent.ExecutionException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.NestedExceptionUtils;
import org.springframework.kafka.KafkaException;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class OutboxPublisher {

    private static final Logger log = LoggerFactory.getLogger(OutboxPublisher.class);
    private static final int BATCH_SIZE = 50;

    private final Outbox outbox;
    private final KafkaTemplate<String, String> kafka;
    private final ObservationRegistry observations;
    private final RuntimeSettings settings;
    private long lastCheck = System.nanoTime();

    OutboxPublisher(Outbox outbox, KafkaTemplate<String, String> kafka, ObservationRegistry observations,
            RuntimeSettings settings) {
        this.outbox = outbox;
        this.kafka = kafka;
        this.observations = observations;
        this.settings = settings;
    }

    @Scheduled(fixedDelayString = "${outbox.poll-interval}")
    void publishPending() throws InterruptedException {
        if (!settings.isOutboxCheckDue(System.nanoTime() - lastCheck)) {
            return;
        }
        lastCheck = System.nanoTime();
        for (Outbox.Entry entry : outbox.oldest(BATCH_SIZE)) {
            Observation observation = continueTrace(entry);
            if (!observation.observeChecked(() -> publish(entry, observation))) {
                return;
            }
        }
    }

    // An entry is deleted only after Kafka confirms it. A crash in between sends it again, so consumers must
    // tolerate duplicates.
    private boolean publish(Outbox.Entry entry, Observation observation) throws InterruptedException {
        try {
            kafka.send(entry.topic(), entry.messageKey(), entry.payload()).get();
        } catch (ExecutionException | KafkaException e) {
            observation.error(e);
            log.warn("Could not publish to {} for order {}, will retry: {}",
                    entry.topic(), entry.messageKey(), NestedExceptionUtils.getMostSpecificCause(e).getMessage());
            return false;
        }
        outbox.delete(entry.id());
        return true;
    }

    // The request that saved the entry has finished by now, so its trace is picked up from the stored value.
    private Observation continueTrace(Outbox.Entry entry) {
        ReceiverContext<Outbox.Entry> context = new ReceiverContext<>(
                (carrier, header) -> header.equals("traceparent") ? carrier.traceParent() : null);
        context.setCarrier(entry);
        return Observation.createNotStarted("outbox.publish", () -> context, observations)
                .contextualName("outbox publish")
                .lowCardinalityKeyValue("topic", entry.topic());
    }
}
