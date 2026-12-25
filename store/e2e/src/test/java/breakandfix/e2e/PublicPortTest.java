package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.net.ConnectException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class PublicPortTest {

    @ParameterizedTest
    @CsvSource({
        "8081, /actuator", "8081, /actuator/health", "8081, /actuator/prometheus",
        "8082, /actuator", "8082, /actuator/listeners/order-placed",
        "8083, /actuator", "8083, /actuator/health",
    })
    void internalPagesAreNotOnThePublicPorts(int port, String path) throws Exception {
        URI uri = URI.create("http://localhost:" + port + path);
        for (String method : new String[] {"GET", "POST", "DELETE"}) {
            HttpRequest request = HttpRequest.newBuilder(uri).method(method, HttpRequest.BodyPublishers.noBody()).build();
            try (HttpClient http = HttpClient.newHttpClient()) {
                assertThat(http.send(request, HttpResponse.BodyHandlers.discarding()).statusCode()).isEqualTo(404);
            }
        }
    }

    @Test
    void internalPortIsNotOpenOnTheHost() {
        assertThatThrownBy(() -> {
            try (Socket socket = new Socket()) {
                socket.connect(new InetSocketAddress("127.0.0.1", 9000), 2000);
            }
        }).isInstanceOf(ConnectException.class);
    }
}
