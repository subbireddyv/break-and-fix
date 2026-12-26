package breakandfix.inventory;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.consumer.Consumer;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.boot.actuate.endpoint.annotation.WriteOperation;
import org.springframework.core.NestedExceptionUtils;
import org.springframework.kafka.listener.RecordInterceptor;
import org.springframework.stereotype.Component;
import tools.jackson.core.JacksonException;

/**
 * Knows which message cannot be read and skips it when somebody asks for that. Every other failing message is still
 * retried, so no order can be lost. Reachable only on the internal port.
 */
@Component
@Endpoint(id = "unreadable")
class UnreadableMessages implements RecordInterceptor<Object, Object> {

    // A message that was sent just before the request is read a moment later and has to be skipped too.
    private static final long NANOS_TO_SKIP = TimeUnit.SECONDS.toNanos(10);

    private static final Logger log = LoggerFactory.getLogger(UnreadableMessages.class);

    private final Map<String, Long> offsetByTopic = new ConcurrentHashMap<>();
    private volatile Long skipUntil;

    @Override
    public ConsumerRecord<Object, Object> intercept(ConsumerRecord<Object, Object> message, Consumer<Object, Object> consumer) {
        Long until = skipUntil;
        if (until == null || System.nanoTime() - until >= 0
                || !offsetByTopic.remove(message.topic(), message.offset())) {
            return message;
        }
        log.warn("Skipped a message of {} that cannot be read", message.topic());
        return null;
    }

    @Override
    public void failure(ConsumerRecord<Object, Object> message, Exception problem, Consumer<Object, Object> consumer) {
        if (NestedExceptionUtils.getMostSpecificCause(problem) instanceof JacksonException) {
            offsetByTopic.put(message.topic(), message.offset());
        }
    }

    @ReadOperation
    Map<String, Long> blocking() {
        return offsetByTopic;
    }

    @WriteOperation
    void skip() {
        skipUntil = System.nanoTime() + NANOS_TO_SKIP;
    }
}
