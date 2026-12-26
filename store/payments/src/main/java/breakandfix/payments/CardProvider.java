package breakandfix.payments;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.boot.actuate.endpoint.annotation.DeleteOperation;
import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.boot.actuate.endpoint.annotation.Selector;
import org.springframework.boot.actuate.endpoint.annotation.WriteOperation;
import org.springframework.stereotype.Component;

/**
 * Simulates the two companies that can charge a card, and how long the main one takes to answer. Its switches are
 * reachable only on the internal port.
 */
@Component
@Endpoint(id = "card-provider")
class CardProvider {

    private static final int MAX_SECONDS = 600;
    private static final Duration MAX_ANSWER_TIME = Duration.ofSeconds(5);

    record State(boolean backup, boolean slow) {
    }

    private record SlowPeriod(Duration answerTime, long endsAt) {

        boolean isOver() {
            return System.nanoTime() - endsAt >= 0;
        }
    }

    private final ObservationRegistry observations;
    private volatile boolean backup;
    private volatile SlowPeriod slowPeriod;

    CardProvider(ObservationRegistry observations) {
        this.observations = observations;
    }

    void charge() {
        String provider = backup ? "backup" : "main";
        Observation.createNotStarted("card.charge", observations)
                .contextualName("charge card at " + provider + " provider")
                .lowCardinalityKeyValue("provider", provider)
                .observe(this::waitForAnswer);
    }

    private void waitForAnswer() {
        SlowPeriod current = slowPeriod;
        if (backup || current == null || current.isOver()) {
            return;
        }
        try {
            Thread.sleep(current.answerTime());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Stopped while waiting for the card provider", e);
        }
    }

    @ReadOperation
    State read() {
        SlowPeriod current = slowPeriod;
        return new State(backup, current != null && !current.isOver());
    }

    /** The slow answers end by themselves, so that they never outlast a caller that is gone. */
    @WriteOperation
    void slowDown(int answerMillis, int seconds) {
        backup = false;
        long duration = TimeUnit.SECONDS.toNanos(Math.clamp(seconds, 1, MAX_SECONDS));
        slowPeriod = new SlowPeriod(
                Duration.ofMillis(Math.clamp(answerMillis, 0, MAX_ANSWER_TIME.toMillis())), System.nanoTime() + duration);
    }

    @WriteOperation
    void use(@Selector String provider) {
        backup = provider.equals("backup");
    }

    @DeleteOperation
    void restoreDefaults() {
        slowPeriod = null;
        backup = false;
    }
}
