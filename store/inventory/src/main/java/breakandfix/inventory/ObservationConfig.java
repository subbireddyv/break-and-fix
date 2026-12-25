package breakandfix.inventory;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationPredicate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.server.observation.ServerRequestObservationContext;

/** Limits metrics and traces to the work done for orders. */
@Configuration
class ObservationConfig {

    @Bean
    ObservationPredicate ignoreHealthAndMetricsRequests() {
        return (name, context) -> !(context instanceof ServerRequestObservationContext request
                && request.getCarrier().getRequestURI().startsWith("/actuator"));
    }

    // The outbox is checked several times a second. Those fast, empty queries would hide a slow one.
    @Bean
    ObservationPredicate ignoreBackgroundQueries() {
        return (name, context) -> !name.startsWith("jdbc.") || hasParent(context);
    }

    private static boolean hasParent(Observation.Context context) {
        return context.getParentObservation() instanceof Observation parent && !parent.isNoop();
    }
}
