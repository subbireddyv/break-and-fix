package breakandfix.inventory;

import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ScheduledFuture;
import org.springframework.boot.actuate.endpoint.annotation.DeleteOperation;
import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.boot.actuate.endpoint.annotation.Selector;
import org.springframework.boot.actuate.endpoint.annotation.WriteOperation;
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.kafka.listener.MessageListenerContainer;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.stereotype.Component;

/** Stops and starts reading from Kafka. Reachable only on the internal port. */
@Component
@Endpoint(id = "listeners")
class ListenersEndpoint {

    private static final int MAX_STOP_SECONDS = 600;

    private final KafkaListenerEndpointRegistry listeners;
    private final TaskScheduler scheduler;
    private ScheduledFuture<?> restart;

    ListenersEndpoint(KafkaListenerEndpointRegistry listeners, TaskScheduler scheduler) {
        this.listeners = listeners;
        this.scheduler = scheduler;
    }

    @ReadOperation
    boolean isRunning(@Selector String listenerId) {
        return find(listenerId).isRunning();
    }

    // The restart is scheduled here so that it happens even if the caller never comes back.
    @DeleteOperation
    synchronized void stop(@Selector String listenerId, int seconds) {
        MessageListenerContainer listener = find(listenerId);
        cancelRestart();
        Duration pause = Duration.ofSeconds(Math.clamp(seconds, 1, MAX_STOP_SECONDS));
        restart = scheduler.schedule(listener::start, Instant.now().plus(pause));
        listener.stop();
    }

    @WriteOperation
    synchronized void start(@Selector String listenerId) {
        MessageListenerContainer listener = find(listenerId);
        cancelRestart();
        listener.start();
    }

    // A restart left over from an earlier stop would otherwise end the next stop too soon.
    private void cancelRestart() {
        if (restart != null) {
            restart.cancel(false);
            restart = null;
        }
    }

    private MessageListenerContainer find(String listenerId) {
        MessageListenerContainer listener = listeners.getListenerContainer(listenerId);
        if (listener == null) {
            throw new IllegalArgumentException("Unknown listener " + listenerId);
        }
        return listener;
    }
}
