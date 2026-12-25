package breakandfix.orders;

import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

class IdempotencyKeyReusedException extends ResponseStatusException {

    IdempotencyKeyReusedException() {
        super(HttpStatus.CONFLICT, "This idempotency key was already used for a different order");
    }
}
