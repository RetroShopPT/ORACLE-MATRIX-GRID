import AppKit
import SwiftUI

struct Engine: Decodable, Identifiable {
    let name: String
    let role: String
    let state: String
    let limit: String
    var id: String { name }
}
struct Host: Decodable {
    let free_gib: Double
    let load_1m: Double
    let logical_cores: Int
    let swap_used_mib: Double?
    let gate: Gate
}
struct Gate: Decodable {
    let heavy_builds: String
    let reasons: [String]
}
struct Dashboard: Decodable {
    let generated_at: String
    let version: String
    let protocol_sections: Int
    let registered_streams: Int
    let repositories: Int
    let host: Host
    let platform_engines: [Engine]
}
let reportURL = FileManager.default.homeDirectoryForCurrentUser
    .appendingPathComponent("Developer/ORACLE-MATRIX-GRID/state/release-readiness.json")
func loadDashboard() throws -> Dashboard {
    try JSONDecoder().decode(Dashboard.self, from: Data(contentsOf: reportURL))
}
struct PlatformView: View {
    @State private var dashboard: Dashboard?
    @State private var failure: String?
    @State private var search = ""
    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text("ORACLE").font(.system(size: 32, weight: .bold, design: .rounded))
                    Text("Universal Intelligence Platform").foregroundStyle(.secondary)
                }
                Spacer()
                Button("Refresh", action: refresh)
            }
            if let d = dashboard {
                Text("Observed: \(d.generated_at)  •  \(d.version)").font(.caption).foregroundStyle(.secondary)
                HStack(spacing: 12) {
                    metric("Free disk", String(format: "%.2f GiB", d.host.free_gib))
                    metric("CPU load (1m)", String(format: "%.2f", d.host.load_1m))
                    metric("Swap", d.host.swap_used_mib.map { String(format: "%.0f MiB", $0) } ?? "Unknown")
                    metric("Projects", "\(d.registered_streams)")
                }
                Text("Heavy operations: \(d.host.gate.heavy_builds) — \(d.host.gate.reasons.joined(separator: "; "))")
                    .font(.callout).foregroundStyle(d.host.gate.heavy_builds == "blocked" ? Color.orange : Color.secondary)
                Text("GPU and Neural Engine utilization: not measured").font(.caption).foregroundStyle(.secondary)
                TextField("Filter engines", text: $search)
                List(d.platform_engines.filter { search.isEmpty || $0.name.localizedCaseInsensitiveContains(search) || $0.role.localizedCaseInsensitiveContains(search) }) { engine in
                    HStack(alignment: .top) {
                        VStack(alignment: .leading, spacing: 3) {
                            Text(engine.name).font(.headline)
                            Text(engine.role).font(.subheadline)
                            Text(engine.limit).font(.caption).foregroundStyle(.secondary)
                        }
                        Spacer()
                        Text(engine.state).font(.caption.weight(.medium))
                            .foregroundStyle(engine.state == "integrated" || engine.state == "implemented" ? Color.green : Color.orange)
                    }.padding(.vertical, 5)
                }
            } else {
                Text(failure ?? "No local report available").foregroundStyle(.secondary)
                Spacer()
            }
        }.padding(24).frame(minWidth: 720, minHeight: 580).onAppear(perform: refresh)
    }
    func metric(_ name: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(name).font(.caption).foregroundStyle(.secondary)
            Text(value).font(.headline.monospacedDigit())
        }.padding(12).frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: 10).fill(Color(nsColor: .controlBackgroundColor)))
    }
    func refresh() {
        do { dashboard = try loadDashboard(); failure = nil }
        catch { dashboard = nil; failure = "Cannot read the local ORACLE snapshot. Refresh through oracle.py dashboard." }
    }
}
final class AppDelegate: NSObject, NSApplicationDelegate {
    var window: NSWindow?
    func applicationDidFinishLaunching(_ notification: Notification) {
        let w = NSWindow(contentViewController: NSHostingController(rootView: PlatformView()))
        w.title = "ORACLE Control Center — Platform"
        w.setContentSize(NSSize(width: 940, height: 710))
        w.center()
        w.makeKeyAndOrderFront(nil)
        window = w
        NSApplication.shared.activate(ignoringOtherApps: true)
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}
if CommandLine.arguments.contains("--self-check") {
    do {
        let d = try loadDashboard()
        guard d.protocol_sections == 37, d.platform_engines.count == 18 else { exit(2) }
        print("SwiftUI Control Center: 37 sections, 18 engines, local snapshot decoded")
        exit(0)
    } catch { print("Snapshot decode failed: \(error)"); exit(1) }
}
let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
