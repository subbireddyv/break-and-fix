package breakandfix.inventory;

import java.util.concurrent.ExecutionException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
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

    OutboxPublisher(Outbox outbox, KafkaTemplate<String, String> kafka) {
        this.outbox = outbox;
        this.kafka = kafka;
    }

    // An entry is deleted only after Kafka confirms it. A crash in between sends it again, so consumers must
    // tolerate duplicates.
    @Scheduled(fixedDelayString = "${outbox.poll-interval}")
    void publishPending() throws InterruptedException {
        for (Outbox.Entry entry : outbox.oldest(BATCH_SIZE)) {
            try {
                kafka.send(entry.topic(), entry.messageKey(), entry.payload()).get();
            } catch (ExecutionException | KafkaException e) {
                log.warn("Could not publish to {} for order {}, will retry: {}",
                        entry.topic(), entry.messageKey(), e.getMessage());
                return;
            }
            outbox.delete(entry.id());
        }
    }
}
