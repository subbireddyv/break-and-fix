package breakandfix.inventory;

import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

@Repository
class Outbox {

    record Entry(long id, String topic, String messageKey, String payload) {
    }

    private final JdbcClient jdbc;
    private final JsonMapper json;

    Outbox(JdbcClient jdbc, JsonMapper json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    // MANDATORY because a message saved outside the business transaction could be lost or sent for work that rolled back.
    @Transactional(propagation = Propagation.MANDATORY)
    public void add(String topic, UUID orderId, Object message) {
        jdbc.sql("INSERT INTO outbox (topic, message_key, payload) VALUES (?, ?, ?)")
                .params(topic, orderId.toString(), json.writeValueAsString(message))
                .update();
    }

    List<Entry> oldest(int limit) {
        return jdbc.sql("SELECT id, topic, message_key, payload FROM outbox ORDER BY id LIMIT ?")
                .param(limit)
                .query(Entry.class)
                .list();
    }

    long count() {
        return jdbc.sql("SELECT count(*) FROM outbox").query(Long.class).single();
    }

    void delete(long id) {
        jdbc.sql("DELETE FROM outbox WHERE id = ?").param(id).update();
    }
}
