package breakandfix.inventory;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.NestedExceptionUtils;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
class KafkaConfig {

    private static final Logger log = LoggerFactory.getLogger(KafkaConfig.class);

    // The default handler skips a message after ten attempts, which would leave its order PENDING forever.
    @Bean
    DefaultErrorHandler retryUntilHandled() {
        DefaultErrorHandler handler =
                new DefaultErrorHandler(new FixedBackOff(1000, FixedBackOff.UNLIMITED_ATTEMPTS));
        handler.setRetryListeners(KafkaConfig::logFailedAttempt);
        return handler;
    }

    private static void logFailedAttempt(ConsumerRecord<?, ?> message, Exception e, int attempt) {
        log.warn("Attempt {} to handle {} for order {} failed, will retry: {}",
                attempt, message.topic(), message.key(), NestedExceptionUtils.getMostSpecificCause(e).getMessage());
    }
}
