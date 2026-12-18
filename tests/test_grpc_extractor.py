"""gRPC extractor tests. Fixtures are trimmed copies of real Online Boutique (bf5eb823) and
OpenTelemetry Demo (0c682831) code, so each pattern is tested against the shape it came from."""

from __future__ import annotations

from pathlib import Path

import pytest

from kenning.agent_tools import format_rpc, grpc_index
from kenning.extractors.grpc import (
    enclosing_function,
    find_clients,
    find_servers,
    parse_proto,
    unique_services,
)

PROTO = """
syntax = "proto3";
package hipstershop;
// -------------Payment service-----------------
service PaymentService {
    rpc Charge(ChargeRequest) returns (ChargeResponse) {}
}
/* block comment with service Fake { rpc X(A) returns (B); } */
service ShippingService {
    rpc GetQuote(GetQuoteRequest) returns (GetQuoteResponse) {}
    rpc ShipOrder(ShipOrderRequest) returns (stream ShipOrderResponse) {}
}
"""


def services() -> dict:  # type: ignore[type-arg]
    return unique_services(parse_proto(PROTO, "protos/demo.proto"))


def test_parse_proto_ignores_comments_and_reads_streams() -> None:
    parsed = services()
    assert sorted(parsed) == ["PaymentService", "ShippingService"]
    ship = parsed["ShippingService"]
    assert [r.method for r in ship.rpcs] == ["GetQuote", "ShipOrder"]
    assert ship.rpcs[1].server_streaming and not ship.rpcs[0].server_streaming
    assert parsed["PaymentService"].line == 5


def test_vendored_proto_copies_collapse_to_one() -> None:
    copies = parse_proto(PROTO, "src/a/proto/demo.proto") + parse_proto(PROTO, "protos/demo.proto")
    assert unique_services(copies)["PaymentService"].file == "protos/demo.proto"


GO_CLIENT = """package main

func (cs *checkoutService) chargeCard(ctx context.Context, amount *pb.Money) (string, error) {
	paymentResp, err := pb.NewPaymentServiceClient(cs.paymentSvcConn).Charge(ctx, &pb.ChargeRequest{
		Amount: amount})
	return paymentResp.GetTransactionId(), err
}

func main() {
	svc.shippingSvcClient = pb.NewShippingServiceClient(c)
}
"""


def test_go_inline_call_and_unused_client() -> None:
    sites = find_clients("src/checkout/main.go", GO_CLIENT, services())
    calls = [(s.service, s.method, s.function) for s in sites if s.method]
    assert calls == [("PaymentService", "Charge", "chargeCard")]
    idle = [(s.service, s.function) for s in sites if not s.method]
    assert idle == [("ShippingService", "main")]


def test_go_server_handlers_can_live_in_another_file_of_the_package() -> None:
    handlers = "package main\n\nfunc (s *server) GetQuote(ctx context.Context, in *pb.Req) {}\n"
    assert find_servers("src/shipping/quote.go", handlers, services()) == []
    found = find_servers("src/shipping/quote.go", handlers, services(), {"ShippingService"})
    assert [(s.service, s.method) for s in found] == [("ShippingService", "GetQuote")]


NODE_SERVER = """const charge = require('./charge');
class HipsterShopServer {
  static ChargeServiceHandler(call, callback) {
    callback(null, charge(call.request));
  }
  loadAllProtos() {
    this.server.addService(
      hipsterShopPackage.PaymentService.service,
      { charge: HipsterShopServer.ChargeServiceHandler.bind(this) }
    );
  }
}
"""


def test_node_server_resolves_bound_handler() -> None:
    (site,) = find_servers("src/paymentservice/server.js", NODE_SERVER, services())
    assert (site.service, site.method, site.line, site.function) == (
        "PaymentService",
        "Charge",
        3,
        "ChargeServiceHandler",
    )


TS_CLIENT = """const client = new ShippingServiceClient(SHIPPING_ADDR, creds.createInsecure());
const ShippingGateway = () => ({
  getQuote(request) {
    return new Promise((resolve, reject) => client.getQuote(request, cb));
  },
});
"""


def test_typescript_gateway_client() -> None:
    sites = find_clients("src/frontend/gateways/rpc/Shipping.gateway.ts", TS_CLIENT, services())
    assert [(s.method, s.function) for s in sites if s.method] == [("GetQuote", "getQuote")]


JAVA_CLIENT = """public class RecommendationService {
  private final ShippingServiceBlockingStub shipping;
  private List<String> quote() {
    return shipping.withDeadlineAfter(timeout, TimeUnit.MILLISECONDS)
        .getQuote(request).getCostUsd();
  }
}
"""


def test_java_injected_stub_with_chained_deadline() -> None:
    sites = find_clients("src/rec/RecommendationService.java", JAVA_CLIENT, services())
    assert [(s.method, s.function) for s in sites if s.method] == [("GetQuote", "quote")]


def test_server_class_is_not_mistaken_for_a_client() -> None:
    java = "public class AdService { private static final AdService service = new AdService(); }"
    assert find_clients("src/ad/AdService.java", java, services()) == []


def test_top_level_calls_have_no_enclosing_function() -> None:
    lines = ["function helper (m) {", "  return m;", "}", "", "client.convert(request, cb);"]
    assert enclosing_function(lines, 4) == ""
    assert enclosing_function(["func main() {", "\tpb.X()", "}"], 1) == "main"


def test_rpc_report_on_a_small_repo(tmp_path: Path) -> None:
    (tmp_path / "protos").mkdir()
    (tmp_path / "protos" / "demo.proto").write_text(PROTO)
    (tmp_path / "src" / "checkout").mkdir(parents=True)
    (tmp_path / "src" / "checkout" / "main.go").write_text(GO_CLIENT)
    (tmp_path / "src" / "payment").mkdir(parents=True)
    (tmp_path / "src" / "payment" / "server.js").write_text(
        NODE_SERVER.replace("hipsterShopPackage", "pkg")
    )
    index = grpc_index(tmp_path)
    report = format_rpc("Charge", *index)
    assert "src/payment/server.js:3 in ChargeServiceHandler (js)" in report
    assert "src/checkout/main.go:4 in chargeCard (go)" in report
    overview = format_rpc("--list", *index)
    assert "ShippingService: 2 rpcs, served: 0" in overview and "NOT served" in overview


REPOS = Path(__file__).resolve().parents[1] / "targets"


@pytest.mark.skipif(not (REPOS / "microservices-demo").exists(), reason="target not fetched")
def test_every_go_client_call_in_online_boutique_is_found() -> None:
    """Coverage check: each hand-written pb.New<Service>Client(...).<Method>( call is linked."""
    import re

    _, _, clients = grpc_index(REPOS / "microservices-demo")
    found_lines = {(c.file, c.line) for c in clients if c.method and c.language == "go"}
    found_services = {(c.file, c.service) for c in clients if c.method and c.language == "go"}
    missing = []
    for path in (REPOS / "microservices-demo" / "src").rglob("*.go"):
        if "genproto" in str(path) or path.name.endswith("_test.go"):
            continue
        rel = str(path.relative_to(REPOS / "microservices-demo"))
        for number, line in enumerate(path.read_text().splitlines(), start=1):
            m = re.search(r"pb\.New(\w+)Client\(", line)
            if not m or m.group(1) == "Health":
                continue
            assigned = re.search(r":?=\s*pb\.New", line) and not re.search(r"\)\s*\.", line)
            # Inline calls are reported on the constructor line; an assigned client must have a
            # call for the same service somewhere in the file.
            ok = (rel, m.group(1)) in found_services if assigned else (rel, number) in found_lines
            if not ok:
                missing.append((rel, number))
    assert not missing, missing
