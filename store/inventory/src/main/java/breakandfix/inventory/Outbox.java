package breakandfix.inventory;

import io.micrometer.tracing.TraceContext;
import io.micrometer.tracing.Tracer;
import io.micrometer.tracing.propagation.Propagator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

@Repository
class Outbox {

    record Entry(long id, String topic, String messageKey, String payload, String traceParent) {
    }

    private final JdbcClient jdbc;
    private final JsonMapper json;
    private final Tracer tracer;
    private final Propagator propagator;

    Outbox(JdbcClient jdbc, JsonMapper json, Tracer tracer, Propagator propagator) {
        this.jdbc = jdbc;
        this.json = json;
        this.tracer = tracer;
        this.propagator = propagator;
    }

    // MANDATORY because a message saved outside the business transaction could be lost or sent for work that rolled back.
    @Transactional(propagation = Propagation.MANDATORY)
    public void add(String topic, UUID orderId, Object message) {
        jdbc.sql("INSERT INTO outbox (topic, message_key, payload, trace_parent) VALUES (?, ?, ?, ?)")
                .params(topic, orderId.toString(), json.writeValueAsString(message), currentTraceParent())
                .update();
    }

    /** The current trace in the W3C traceparent format, or null outside a trace. */
    private String currentTraceParent() {
        TraceContext context = tracer.currentTraceContext().context();
        if (context == null) {
            return null;
        }
        Map<String, String> headers = new HashMap<>();
        propagator.inject(context, headers, Map::put);
        return headers.get("traceparent");
    }

    List<Entry> oldest(int limit) {
        return jdbc.sql("SELECT id, topic, message_key, payload, trace_parent FROM outbox ORDER BY id LIMIT ?")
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
