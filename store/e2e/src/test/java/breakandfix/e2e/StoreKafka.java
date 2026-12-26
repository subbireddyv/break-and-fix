package breakandfix.e2e;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;

final class StoreKafka {

    private static final Map<String, Object> BROKER = Map.of("bootstrap.servers", "localhost:9092");

    private StoreKafka() {
    }

    static void send(String topic, UUID orderId, String payload) {
        try (var producer = new KafkaProducer<>(BROKER, new StringSerializer(), new StringSerializer())) {
            producer.send(new ProducerRecord<>(topic, orderId.toString(), payload)).get(10, TimeUnit.SECONDS);
        } catch (Exception e) {
            throw new IllegalStateException("Could not send to " + topic, e);
        }
    }

    /** Reads a topic from the start until lastOrder appears, and returns the order ids in the order they arrived. */
    static List<UUID> orderIdsUpTo(String topic, UUID lastOrder) {
        List<UUID> orderIds = new ArrayList<>();
        Instant deadline = Instant.now().plusSeconds(20);
        try (var consumer = new KafkaConsumer<>(BROKER, new StringDeserializer(), new StringDeserializer())) {
            // Kafka creates each topic with a single partition, so messages keep the order they were sent in.
            List<TopicPartition> partitions = List.of(new TopicPartition(topic, 0));
            consumer.assign(partitions);
            consumer.seekToBeginning(partitions);
            while (Instant.now().isBefore(deadline)) {
                for (ConsumerRecord<String, String> message : consumer.poll(Duration.ofMillis(500))) {
                    // The key, because the failure tests leave messages behind whose content nobody can read.
                    UUID orderId = UUID.fromString(message.key());
                    orderIds.add(orderId);
                    if (orderId.equals(lastOrder)) {
                        return orderIds;
                    }
                }
            }
        }
        throw new AssertionError("No message for order " + lastOrder + " on " + topic);
    }
}
