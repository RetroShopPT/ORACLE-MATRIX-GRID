import AppKit
import SwiftUI
import Charts
import Security

struct Engine: Decodable, Identifiable {
    let name: String, role: String, state: String, limit: String
    var id: String { name }
}
struct Gate: Decodable { let heavy_builds: String; let reasons: [String]; let min_free_gib: Int? }
struct Host: Decodable {
    let free_gib: Double, load_1m: Double
    let logical_cores: Int
    let swap_used_mib: Double?
    let gate: Gate
    let compilation_gate: CompilationGate?
}
struct CompilationGate: Decodable { let status: String; let reasons: [String]; let max_jobs: Int }
struct LocalModel: Decodable, Identifiable {
    let id: String, status: String, role: String
    let bytes: Int64, diagnostic_passed: Int, diagnostic_total: Int
}
struct RegistryAction: Decodable, Identifiable { let module: String, action: String, status: String; var id: String { module + action } }
struct ModelRegistry: Decodable {
    let schema: String, observed_at: String
    let models: [LocalModel], heavy_allowed: Bool, runtime_ready: Bool
    let learning: [String:Int], rag: [String:Int]
    let pending_evaluations: [String]
    let next_actions: [RegistryAction]?
}
func loadRegistry() throws -> ModelRegistry {
    let file = base.appendingPathComponent("olie-cortex-registry.json")
    let info = try file.resourceValues(forKeys: [.fileSizeKey, .isRegularFileKey, .isSymbolicLinkKey])
    guard info.isRegularFile == true, info.isSymbolicLink == false, let size = info.fileSize, size > 0, size < 32768 else { throw CocoaError(.fileReadCorruptFile) }
    let report = try JSONDecoder().decode(ModelRegistry.self, from: Data(contentsOf: file))
    guard report.schema == "olie.cortex-registry.v1", report.models.count <= 3 else { throw CocoaError(.fileReadCorruptFile) }
    return report
}
struct GridSnapshot: Decodable {
    let schema: String, observed_at: String, status: String
    let tailscale_running: Bool, tailscale_ipv4_available: Bool, private_state_ready: Bool
    let certificate_bind_matches: Bool, listener_started: Bool, enrollment_performed: Bool, remote_jobs_started: Bool
    let peer_count: Int, free_gib: Double, storage_gate: Bool
    var date: Date? { ISO8601DateFormatter().date(from: observed_at) }
    var fresh: Bool { guard let date = date else { return false }; let age = Date().timeIntervalSince(date); return age >= 0 && age < 300 }
}
struct Job: Decodable, Identifiable { let id: Int; let kind: String; let status: String; let finished: String? }
struct Reservation: Decodable, Identifiable { let repo: String, acquired: String; var id: String { repo } }
struct ReleaseGate: Decodable, Identifiable { let name: String, state: String; var id: String { name } }
struct Stream: Decodable, Identifiable { let name: String; let repo: String?; var id: String { name } }
struct EvolutionPoint: Decodable, Identifiable {
    let day: String, metric: String; let count: Int
    var id: String { day + metric }
}
struct EvidenceMetric: Decodable, Identifiable {
    let id: String, node: String, observed_at: String, kind: String, label: String, unit: String
    let baseline: Double?, candidate: Double?, total: Int?, passed: Bool?, value: Int?
}
struct StudioSnapshot: Decodable {
    let evolution_metrics: [EvidenceMetric]?
    let evolution_history: [EvolutionPoint]?
    let generated_at: String, version: String
    let commit: String?
    let protocol_sections: Int, registered_streams: Int, repositories: Int
    let host: Host
    let platform_engines: [Engine]
    let jobs: [Job]?, reservations: [Reservation]?, release_gates: [ReleaseGate]?
    let evidence_count: Int?, knowledge_count: Int?
    let capabilities: [String:String]
    let configured_projects: [Stream]?
    let evolution_cycles: Int?, plugin_observations: Int?
    let release_ready: Bool
}
let base = (Bundle.main.object(forInfoDictionaryKey: "OracleStatePath") as? String).map { URL(fileURLWithPath: $0, isDirectory: true) } ?? FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Developer/ORACLE-MATRIX-GRID/state")
func loadSnapshot() throws -> StudioSnapshot {
    let file = base.appendingPathComponent("release-readiness.json")
    let size = try file.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
    guard size > 0, size < 1_048_576 else { throw CocoaError(.fileReadCorruptFile) }
    return try JSONDecoder().decode(StudioSnapshot.self, from: Data(contentsOf: file))
}
func loadGrid() throws -> GridSnapshot {
    let file = base.appendingPathComponent("matrix-grid-studio.json")
    let info = try file.resourceValues(forKeys: [.fileSizeKey, .isRegularFileKey, .isSymbolicLinkKey])
    guard info.isRegularFile == true, info.isSymbolicLink == false, let size = info.fileSize, size > 0, size < 32768 else { throw CocoaError(.fileReadCorruptFile) }
    let report = try JSONDecoder().decode(GridSnapshot.self, from: Data(contentsOf: file))
    guard report.schema == "matrix-grid.studio.v1", report.peer_count >= 0, report.free_gib.isFinite, report.free_gib >= 0 else { throw CocoaError(.fileReadCorruptFile) }
    return report
}
let gridOnly = Bundle.main.bundleIdentifier == "org.oraclegrid.community.matrixgrid.studio" || CommandLine.arguments.contains("--grid")
enum Section: String, CaseIterable, Identifiable {
    case overview = "Overview", engines = "Engines", intelligence = "Intelligence", projects = "Projects", matrix = "Matrix Grid", remote = "Remote Desktop", security = "Security", settings = "Settings"
    var id: String { rawValue }
    var icon: String {
        switch self {
        case .overview: return "square.grid.2x2"
        case .engines: return "cpu"
        case .intelligence: return "brain"
        case .projects: return "folder"
        case .matrix: return "point.3.connected.trianglepath.dotted"
        case .remote: return "desktopcomputer"
        case .security: return "shield"
        case .settings: return "gearshape"
        }
    }
}
struct Palette {
    let dark: Bool, increased: Bool
    var canvas: Color { rgb(dark ? 0x17191E : 0xEEF0F4) }
    var surface: Color { rgb(dark ? 0x272C35 : 0xFFFFFF) }
    var selected: Color { rgb(dark ? 0x3B2734 : 0xFFF0F5) }
    var title: Color { rgb(dark ? 0xF3F5FA : 0x18202D) }
    var quiet: Color { increased ? title : rgb(dark ? 0xBEC8D7 : 0x455063) }
    var border: Color { rgb(dark ? 0x7C889A : 0x707A89) }
    var accent: Color { rgb(dark ? 0xFF81B0 : 0xA70D46) }
    var green: Color { rgb(dark ? 0x85D9A8 : 0x146B3A) }
    var amber: Color { rgb(dark ? 0xFFD284 : 0x8B5100) }
    func rgb(_ v: UInt32) -> Color { Color(red: Double(v >> 16 & 255)/255, green: Double(v >> 8 & 255)/255, blue: Double(v & 255)/255) }
}
struct StudioView: View {
    @Environment(\.colorScheme) var scheme
    @Environment(\.colorSchemeContrast) var contrast
    @State var data: StudioSnapshot?
    @State var section: Section = gridOnly ? .matrix : .overview
    @State private var grid: GridSnapshot? = nil
    @State private var registry: ModelRegistry? = nil
    @State private var error: String?
    @State private var search = ""
    @State private var copied = false
    var previewMode = false
    var p: Palette { Palette(dark: scheme == .dark, increased: contrast == .increased) }
    var body: some View {
        HStack(spacing: 0) {
            sidebar
            Divider()
            VStack(alignment: .leading, spacing: 15) {
                HStack(alignment: .center) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(section.rawValue).font(.system(size: 28, weight: .bold)).foregroundStyle(p.title)
                            .accessibilityAddTraits(.isHeader)
                        Text(gridOnly ? "Distributed Compute Studio" : "ORACLE Control Center · DS03").font(.subheadline).foregroundStyle(p.quiet)
                    }
                    Spacer()
                    Button(action: refresh) { Label("Refresh", systemImage: "arrow.clockwise") }
                        .buttonStyle(.bordered)
                }
                if let d = data {
                    Text("Snapshot: \(d.generated_at)  •  \(d.version)").font(.system(size: 11, design: .monospaced)).foregroundStyle(p.quiet)
                    if previewMode {
                        VStack(alignment: .leading, spacing: 15) { content(d) }.frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading).clipped()
                    } else {
                        ScrollView { VStack(alignment: .leading, spacing: 15) { content(d) }.frame(maxWidth: .infinity, alignment: .leading) }
                    }
                } else if section == .matrix {
                    ScrollView { VStack(alignment: .leading, spacing: 15) { matrixContent() }.frame(maxWidth: .infinity, alignment: .leading) }
                } else {
                    Text(error ?? "No local snapshot available").foregroundStyle(p.quiet)
                    Spacer()
                }
            }.padding(24).frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        }.background(p.canvas).foregroundStyle(p.title).frame(minWidth: 900, minHeight: 620)
            .onAppear { refresh() }
    }
    var sidebar: some View {
        VStack(alignment: .leading, spacing: 13) {
            Text(gridOnly ? "MATRIX" : "ORACLE").font(.system(size: 28, weight: .black, design: .monospaced)).foregroundStyle(p.accent)
            Text("S T U D I O").font(.system(size: 12, weight: .bold, design: .monospaced))
            Divider().padding(.vertical, 4)
            ForEach(gridOnly ? [Section.matrix, .remote, .security] : Section.allCases) { entry in
                Button {
                    section = entry; search = ""; copied = false
                } label: {
                    HStack(spacing: 10) {
                        Image(systemName: entry.icon).frame(width: 20)
                        Text(entry.rawValue).lineLimit(1).minimumScaleFactor(0.85)
                        Spacer(minLength: 0)
                        if section == entry { Image(systemName: "checkmark").font(.caption) }
                    }.font(.system(size: 13, weight: section == entry ? .bold : .medium, design: .monospaced))
                    .padding(11).foregroundStyle(section == entry ? p.accent : p.title)
                    .background(section == entry ? p.selected : .clear, in: RoundedRectangle(cornerRadius: 8))
                    .overlay(RoundedRectangle(cornerRadius: 8).stroke(section == entry ? p.accent : .clear, lineWidth: 2))
                }.buttonStyle(.plain).accessibilityAddTraits(section == entry ? .isSelected : [])
            }
            Spacer()
            Label("Local snapshot", systemImage: "lock.shield").font(.caption).foregroundStyle(p.quiet)
        }.padding(18).frame(width: 248).frame(maxHeight: .infinity, alignment: .topLeading).background(p.surface)
    }
    @ViewBuilder func content(_ d: StudioSnapshot) -> some View {
        switch section {
        case .overview:
            HStack(spacing: 12) {
                metric("ENGINES", "\(d.platform_engines.count)", "cpu")
                metric("PROJECTS", "\(d.registered_streams)", "folder")
                metric("FREE DISK", String(format: "%.2f GiB", d.host.free_gib), "internaldrive")
            }
            panel("RESOURCE GUARD", "shield") { guardStatus(d); compilationStatus(d) }
            panel("INTELLIGENCE", "brain") {
                HStack(spacing: 16) {
                    stat("Evolution cycles", d.evolution_cycles)
                    stat("Plugin observations", d.plugin_observations)
                    stat("Evidence records", d.evidence_count)
                }
                Text("Read-only observations. No unverified execution or stable promotion.").font(.caption).foregroundStyle(p.quiet)
            }
            panel("RECENT JOBS", "clock") {
                if let jobs = d.jobs, !jobs.isEmpty {
                    ForEach(jobs.prefix(5)) { j in
                        HStack { Text(j.kind); Spacer(); Text(j.status).foregroundStyle(j.status == "succeeded" ? p.green : p.amber) }
                        Divider()
                    }
                } else { Text("No recorded jobs").foregroundStyle(p.quiet) }
            }
        case .engines:
            TextField("Filter engines", text: $search).textFieldStyle(.roundedBorder)
            ForEach(d.platform_engines.filter { search.isEmpty || $0.name.localizedCaseInsensitiveContains(search) || $0.role.localizedCaseInsensitiveContains(search) }) { e in
                panel(e.name.uppercased(), "cpu") {
                    HStack { Text(e.role); Spacer(); Text(e.state).font(.caption.weight(.semibold)).foregroundStyle(e.state == "integrated" || e.state == "implemented" ? p.green : p.amber) }
                    Text(e.limit).font(.caption).foregroundStyle(p.quiet).fixedSize(horizontal: false, vertical: true)
                }
            }
        case .intelligence:
            panel("AI EVOLUTION", "chart.bar.xaxis") {
                if let points = d.evolution_history, !points.isEmpty {
                    Chart(points) { point in
                        BarMark(x: .value("UTC day", point.day), y: .value("Events", point.count))
                            .foregroundStyle(by: .value("Metric", point.metric))
                            .position(by: .value("Metric", point.metric))
                    }.frame(height: 220)
                    Text("Recorded activity, not an intelligence or accuracy score. No history is invented.").font(.caption).foregroundStyle(p.quiet)
                } else { Text("No recorded activity history yet.").foregroundStyle(p.quiet) }
            }
            registryContent()
            panel("AI QUALITY & PERFORMANCE", "chart.bar.xaxis") {
                if let metrics = d.evolution_metrics, !metrics.isEmpty {
                    ForEach(["llm_accuracy", "synthetic_accuracy"], id: \.self) { kind in
                        let rows = metrics.filter { $0.kind == kind }
                        if !rows.isEmpty {
                            Text(kind == "llm_accuracy" ? "Language model tests" : "Non-LLM synthetic tests").font(.headline)
                            Chart(rows) { r in
                                if let b = r.baseline, let a = r.candidate {
                                    BarMark(x: .value("Benchmark", r.label), y: .value("Accuracy %", b)).foregroundStyle(by: .value("Phase", "Baseline")).position(by: .value("Phase", "Baseline"))
                                    BarMark(x: .value("Benchmark", r.label), y: .value("Accuracy %", a)).foregroundStyle(by: .value("Phase", "Candidate")).position(by: .value("Phase", "Candidate"))
                                }
                            }.chartYScale(domain: 0...100).frame(height: 180)
                            ForEach(rows) { r in
                                Text("\(r.node) · \(r.label) · n=\(r.total ?? 0) · \(String(r.observed_at.prefix(10)))").font(.caption).foregroundStyle(p.quiet)
                            }
                        }
                    }
                    ForEach(metrics.filter { $0.baseline == nil }) { r in
                        Text("\(r.node) · \(r.label): \(r.value ?? 0) \(r.unit) · \(r.passed == true ? "PASS" : "FAIL")").font(.callout)
                    }
                    Text("Separate evidence sets; no cross-model ranking. Cold process time includes load. Remote snapshots are manually imported; missing nodes are not zero.").font(.caption).foregroundStyle(p.quiet)
                } else { Text("No verified evaluations imported.").foregroundStyle(p.quiet) }
            }
            panel("LEARNING", "brain") {
                HStack { stat("Autonomous cycles", d.evolution_cycles); stat("Tool observations", d.plugin_observations); stat("Knowledge notes", d.knowledge_count) }
            }
            ForEach(d.capabilities.keys.filter { $0.lowercased().contains("olie") || $0.contains("learning") || $0.contains("evolution") || $0.contains("bridge") }.sorted(), id: \.self) { key in
                panel(key.replacingOccurrences(of: "_", with: " ").uppercased(), "sparkles") {
                    Text(d.capabilities[key] ?? "Unknown").font(.callout).fixedSize(horizontal: false, vertical: true)
                }
            }
        case .projects:
            TextField("Filter configured projects", text: $search).textFieldStyle(.roundedBorder)
            panel("CONFIGURED PROJECTS", "folder") {
                if let streams = d.configured_projects {
                    ForEach(streams.filter { search.isEmpty || $0.name.localizedCaseInsensitiveContains(search) }) { s in
                        VStack(alignment: .leading, spacing: 4) { Text(s.name).fontWeight(.semibold); Text(s.repo ?? "No repository configured").font(.caption).foregroundStyle(p.quiet) }; Divider()
                    }
                } else { Text("Refresh the local report to load project names.").foregroundStyle(p.quiet) }
            }
        case .matrix:
            matrixContent()
        case .remote:
            panel("MACBOOK PRO — LOCAL HOST", "laptopcomputer") {
                HStack { metric("CPU LOAD (1m)", String(format: "%.2f", d.host.load_1m), "cpu"); metric("FREE DISK", String(format: "%.2f GiB", d.host.free_gib), "internaldrive") }
                Text("Logical cores: \(d.host.logical_cores)  •  Swap: \(d.host.swap_used_mib.map { String(format: "%.0f MiB", $0) } ?? "Unknown")").font(.caption).foregroundStyle(p.quiet)
                guardStatus(d)
            }
            panel("REMOTE DESKTOP COMMANDER", "desktopcomputer") {
                Label("Chat-mediated connector", systemImage: "link").foregroundStyle(p.accent)
                Text("Remote execution is requested through an authorized ChatGPT session. Direct connector authentication is not implemented in this app.").font(.callout).fixedSize(horizontal: false, vertical: true)
                Button { NSPasteboard.general.clearContents(); NSPasteboard.general.setString("Use ORACLE v1 and Remote Desktop Commander on the authorized MacBook Pro. Run oracle.py host doctor, report resource gate and reservations, respect the 25 GiB free disk floor and do not modify any other project.", forType: .string); copied = true } label: { Label(copied ? "Request copied" : "Copy diagnostic request", systemImage: copied ? "checkmark" : "doc.on.doc") }
                Text("Paste the request into ChatGPT. No command is executed by copying it.").font(.caption).foregroundStyle(p.quiet)
            }
            panel("RESERVATIONS", "lock") {
                if let reservations = d.reservations { if reservations.isEmpty { Text("No active reservations") } else { ForEach(reservations) { r in Text(r.repo).font(.callout) } } }
                else { Text("Reservation status unavailable").foregroundStyle(p.quiet) }
            }
        case .settings:
            panel("API CREDENTIALS", "key") {
                CredentialEditor(palette: p, previewMode: previewMode)
            }
            panel("CONNECTED APPLICATIONS", "link") {
                Text("GitHub, Google Drive, Remote Desktop Commander and other ChatGPT connectors retain their existing account authorization. No connector tokens are copied here.").font(.callout).fixedSize(horizontal: false, vertical: true)
            }
        case .security:
            panel("RELEASE READINESS", "shield") {
                Label(d.release_ready ? "Ready" : "Not stable — review required", systemImage: d.release_ready ? "checkmark.circle" : "exclamationmark.triangle").foregroundStyle(d.release_ready ? p.green : p.amber)
                ForEach(d.release_gates ?? []) { g in
                    VStack(alignment: .leading, spacing: 4) { Text(g.name).fontWeight(.semibold); Text(g.state).font(.caption).foregroundStyle(p.quiet) }; Divider()
                }
            }
        }
    }
    @ViewBuilder func registryContent() -> some View {
        panel("LOCAL MODEL REGISTRY", "brain.head.profile") {
            if let r = registry {
                Text("Last observation: " + r.observed_at).font(.caption).foregroundStyle(p.quiet)
                Label(r.heavy_allowed && r.runtime_ready ? "Inference eligible for review at observation" : "Inference gated at observation", systemImage: "shield")
                    .foregroundStyle(r.heavy_allowed && r.runtime_ready ? p.green : p.amber)
                ForEach(r.models) { model in
                    VStack(alignment: .leading, spacing: 5) {
                        Text(model.id).font(.callout.weight(.semibold))
                        Text(model.status.replacingOccurrences(of: "_", with: " ")).font(.caption).foregroundStyle(p.quiet)
                        Text(String(format: "%.2f GiB", Double(model.bytes)/1073741824) + " · " + (model.diagnostic_total == 0 ? "Awaiting independent evaluation" : "Diagnostic: \(model.diagnostic_passed)/\(model.diagnostic_total)"))
                            .font(.caption).foregroundStyle(p.quiet)
                    }
                    Divider()
                }
                HStack { stat("Host observations", r.learning["host_observations"]); stat("Current indexes", r.rag["current_projects"]); stat("Pending evaluation", r.pending_evaluations.count) }
                Text("Stale indexes: " + (r.rag["stale_projects"].map(String.init) ?? "Unknown") + " · Semantic indexes: " + (r.rag["semantic_projects"].map(String.init) ?? "Unknown") + " · Historical verification; no automatic promotion.").font(.caption).foregroundStyle(p.quiet)
                if let actions = r.next_actions, !actions.isEmpty {
                    Divider()
                    Text("Pending intelligence tasks").font(.caption.weight(.semibold))
                    ForEach(actions) { action in
                        VStack(alignment: .leading, spacing: 4) {
                            Text(action.module + " · " + action.action.replacingOccurrences(of: "_", with: " ")).font(.caption)
                            Text(action.status.replacingOccurrences(of: "_", with: " ")).font(.caption2).foregroundStyle(p.quiet)
                        }
                    }
                }
            } else {
                Text("No local model registry report. Refresh using the reviewed Cortex registry command.").font(.caption).foregroundStyle(p.quiet)
            }
        }
    }
    @ViewBuilder func matrixContent() -> some View {
        if let g = grid {
            panel("GRID STATUS", "point.3.connected.trianglepath.dotted") {
                Label(g.fresh ? "Recent observation" : "Historical observation — refresh required", systemImage: g.fresh ? "clock" : "exclamationmark.triangle")
                    .foregroundStyle(g.fresh ? p.green : p.amber)
                Text(g.observed_at).font(.caption.monospaced()).foregroundStyle(p.quiet)
                HStack(spacing: 12) {
                    metric("TAILSCALE PEERS", String(g.peer_count), "network")
                    metric("FREE DISK", String(format: "%.1f GiB", g.free_gib), "internaldrive")
                }
                Text("Visible peers are not enrolled workers. No live job status is inferred.").font(.caption).foregroundStyle(p.quiet)
            }
            panel("PRIMARY NODE · MACBOOK PRO", "laptopcomputer") {
                gridRow("Tailscale", g.tailscale_running ? "Running at observation" : "Not observed", g.tailscale_running)
                gridRow("Private IPv4", g.tailscale_ipv4_available ? "Available" : "Unavailable", g.tailscale_ipv4_available)
                gridRow("Host identity", g.private_state_ready && g.certificate_bind_matches ? "Staged · identity checked" : "Preparation needed", g.private_state_ready && g.certificate_bind_matches)
                gridRow("Disk reservation", g.storage_gate ? "Above 25 GiB" : "Blocked", g.storage_gate)
            }
            panel("WORKER ADMISSION", "lock.shield") {
                gridRow("Listener", g.listener_started ? "Reported started" : "Not started by diagnostic", false)
                gridRow("Enrollment", g.enrollment_performed ? "Reported performed" : "Not performed by diagnostic", false)
                gridRow("Remote jobs", g.remote_jobs_started ? "Reported started" : "Not started by diagnostic", false)
                Text("Windows and Linux nodes require separate authenticated enrollment and verified execution.").font(.caption).foregroundStyle(p.quiet)
            }
        } else {
            panel("GRID STATUS", "network.slash") {
                Text("No validated local diagnostic snapshot available.").foregroundStyle(p.quiet)
                Text("Refresh using the reviewed Matrix Grid host diagnostic. This view never enrolls a node or starts a listener.").font(.caption).foregroundStyle(p.quiet)
            }
        }
        panel("DIAGNOSTICS", "terminal") {
            Button { NSPasteboard.general.clearContents(); NSPasteboard.general.setString("Use ORACLE to refresh the read-only MATRIX GRID host diagnostic. No listener, enrollment, remote jobs or private artifacts.", forType: .string); copied = true } label: { Label(copied ? "Request copied" : "Copy diagnostic request", systemImage: copied ? "checkmark" : "doc.on.doc") }
        }
    }
    func gridRow(_ label: String, _ detail: String, _ good: Bool) -> some View {
        HStack { Text(label); Spacer(); Label(detail, systemImage: good ? "checkmark.circle" : "circle.dotted").foregroundStyle(good ? p.green : p.quiet) }
    }
    @ViewBuilder func compilationStatus(_ d: StudioSnapshot) -> some View {
        Divider()
        if let gate = d.host.compilation_gate {
            Label(gate.status == "eligible_for_review" ? "Compilation eligible for review" : "Compilation blocked", systemImage: "hammer")
                .foregroundStyle(gate.status == "eligible_for_review" ? p.green : p.amber)
            ForEach(gate.reasons, id: \.self) { Text($0).font(.caption).foregroundStyle(p.quiet) }
        } else { Text("Compilation gate not included in this report").font(.caption).foregroundStyle(p.quiet) }
        Text("Free space above reserve: " + String(format: "%.1f GiB", max(0, d.host.free_gib - Double(d.host.gate.min_free_gib ?? 25)))).font(.caption).foregroundStyle(p.quiet)
    }
    func guardStatus(_ d: StudioSnapshot) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Label(d.host.gate.heavy_builds == "blocked" ? "Heavy operations blocked" : "Eligible for review", systemImage: d.host.gate.heavy_builds == "blocked" ? "exclamationmark.triangle.fill" : "checkmark.shield")
                .foregroundStyle(d.host.gate.heavy_builds == "blocked" ? p.amber : p.green)
            Text("Minimum free disk: \(d.host.gate.min_free_gib ?? 25) GiB. CPU load is not CPU utilization. GPU and Neural Engine utilization are not measured.").font(.caption).foregroundStyle(p.quiet)
            ForEach(d.host.gate.reasons, id: \.self) { Text($0).font(.caption).foregroundStyle(p.amber) }
        }
    }
    func metric(_ title: String, _ value: String, _ icon: String) -> some View {
        panel(title, icon) { Text(value).font(.system(size: 25, weight: .bold, design: .monospaced)).monospacedDigit().minimumScaleFactor(0.65).lineLimit(1) }
    }
    func stat(_ label: String, _ value: Int?) -> some View {
        VStack(alignment: .leading, spacing: 5) { Text(label).font(.caption).foregroundStyle(p.quiet); Text(value.map(String.init) ?? "—").font(.title2.monospacedDigit().bold()) }.frame(maxWidth: .infinity, alignment: .leading)
    }
    func panel<C: View>(_ title: String, _ symbol: String, @ViewBuilder content: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Label(title, systemImage: symbol).font(.system(size: 12, weight: .bold, design: .monospaced)).foregroundStyle(p.accent).accessibilityAddTraits(.isHeader)
            content()
        }.padding(15).frame(maxWidth: .infinity, alignment: .leading)
            .background(p.surface, in: RoundedRectangle(cornerRadius: 13))
            .overlay(RoundedRectangle(cornerRadius: 13).stroke(p.border, lineWidth: p.increased ? 2 : 1))
    }
    func refresh() { grid = try? loadGrid(); registry = try? loadRegistry(); do { data = try loadSnapshot(); error = nil } catch { data = nil; self.error = "Unable to read local report. Refresh via oracle.py dashboard." } }
}
enum CredentialProvider: String, CaseIterable, Identifiable {
    case openai = "OpenAI", gemini = "Gemini", claude = "Claude", wolfram = "Wolfram"
    var id: String { rawValue }
    var account: String { rawValue.lowercased() }
}
struct CredentialEditor: View {
    let palette: Palette
    var previewMode = false
    @State private var provider: CredentialProvider = .gemini
    @State private var secret = ""
    @State private var notice = "Enter a new API key locally. It will not be shown again."
    private func query() -> [String:Any] {
        [kSecClass as String:kSecClassGenericPassword,
         kSecAttrService as String:"org.oraclegrid.community.api",
         kSecAttrAccount as String:provider.account,
         kSecAttrSynchronizable as String:false]
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Picker("Provider", selection: $provider) {
                ForEach(CredentialProvider.allCases) { p in Text(p.rawValue).tag(p) }
            }.onChange(of: provider) { _ in secret = ""; notice = "Enter a new API key locally. It will not be shown again." }
            if previewMode {
                Text("API key or AppID").foregroundStyle(palette.quiet).padding(6).frame(maxWidth: .infinity, alignment: .leading).background(palette.canvas, in: RoundedRectangle(cornerRadius: 5))
            } else {
                SecureField(provider == .wolfram ? "Wolfram AppID" : "API key", text: $secret)
                    .textFieldStyle(.roundedBorder)
                    .accessibilityLabel("Credential for " + provider.rawValue)
            }
            Button("Save or replace in Keychain", action: save).disabled(secret.isEmpty)
                .buttonStyle(.borderedProminent).tint(palette.accent)
            Text(notice).font(.caption).foregroundStyle(palette.quiet)
            Text("No API requests are made on save. A later explicit probe may require macOS Keychain approval and may be billed. Never use a key that has been shared in chat.").font(.caption).foregroundStyle(palette.quiet).fixedSize(horizontal: false, vertical: true)
        }
    }
    private func save() {
        let value = secret
        secret = ""
        guard !value.isEmpty, value.utf8.count <= 4096, !value.contains(where: { $0.isWhitespace }) else { notice = "Invalid key format."; return }
        let item = query()
        let bytes = Data(value.utf8)
        var code = SecItemUpdate(item as CFDictionary, [kSecValueData as String:bytes] as CFDictionary)
        if code == errSecItemNotFound {
            var fields = item
            fields[kSecValueData as String] = bytes
            code = SecItemAdd(fields as CFDictionary, nil)
        }
        notice = code == errSecSuccess ? "Saved in macOS Keychain. No live API check performed." : "Keychain save failed. No key displayed."
    }
}
final class Delegate: NSObject, NSApplicationDelegate {
    var window: NSWindow?
    func applicationDidFinishLaunching(_ notification: Notification) {
        let w = NSWindow(contentViewController: NSHostingController(rootView: StudioView(data: try? loadSnapshot())))
        w.title = gridOnly ? "MATRIX GRID — Studio" : "ORACLE Control Center — Studio DS03"
        w.setContentSize(NSSize(width: 1080, height: 740)); w.minSize = NSSize(width: 900, height: 620)
        w.center(); w.makeKeyAndOrderFront(nil); window = w
        NSApplication.shared.activate(ignoringOtherApps: true)
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}
if CommandLine.arguments.contains("--self-check") {
    do {
        let d = try loadSnapshot()
        guard d.protocol_sections == 37, d.platform_engines.count == 18, Section.allCases.count == 8 else { exit(2) }
        print("Studio: 37 sections, 18 engines, eight navigation views, snapshot decoded")
        exit(0)
    } catch { print("Snapshot decode failed"); exit(1) }
}
if CommandLine.arguments.contains("--preview") {
    let _ = NSApplication.shared
    MainActor.assumeIsolated {
        do {
            let d = try loadSnapshot()
            for section in [Section.overview, .remote, .settings, .matrix] {
                let view = StudioView(data: d, section: section, previewMode: true).frame(width: 1080, height: 740).environment(\.colorScheme, .dark)
                let renderer = ImageRenderer(content: view)
                renderer.scale = 1
                guard let image = renderer.nsImage, let tiff = image.tiffRepresentation,
                      let bitmap = NSBitmapImageRep(data: tiff), let png = bitmap.representation(using: .png, properties: [:]) else { exit(3) }
                let filename = section == .overview ? "studio-overview-ds03.png" : section == .remote ? "studio-remote-ds03.png" : section == .matrix ? "studio-matrix-ds03.png" : "studio-settings-ds03.png"
                try png.write(to: base.appendingPathComponent(filename), options: .atomic)
            }
        } catch { exit(1) }
    }
    exit(0)
}
let app = NSApplication.shared
let delegate = Delegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()

