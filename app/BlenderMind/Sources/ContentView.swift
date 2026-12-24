import SwiftUI

struct ContentView: View {
    @EnvironmentObject private var engine: Engine

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 0) {
                // Links: was der Charakter sieht
                VStack(spacing: 0) {
                    ZStack {
                        Color.black
                        if let img = engine.povImage {
                            Image(nsImage: img)
                                .resizable()
                                .interpolation(.medium)
                                .aspectRatio(4.0 / 3.0, contentMode: .fit)
                        } else {
                            VStack(spacing: 8) {
                                Image(systemName: "eye")
                                    .font(.system(size: 34))
                                    .foregroundStyle(.white.opacity(0.5))
                                Text("Noch kein Bild — Start drücken")
                                    .foregroundStyle(.white.opacity(0.6))
                            }
                        }
                    }
                    .aspectRatio(4.0 / 3.0, contentMode: .fit)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .padding(8)

                    HStack(spacing: 8) {
                        if engine.running {
                            ProgressView().controlSize(.small)
                        }
                        Text(engine.status)
                            .font(.callout)
                            .foregroundStyle(.secondary)
                            .lineLimit(3)
                            .truncationMode(.tail)
                        Spacer()
                    }
                    .padding(.horizontal, 12)
                    .padding(.bottom, 8)
                }
                .frame(minWidth: 470, maxWidth: .infinity)

                Divider()

                // Rechts: was er denkt und tut
                VStack(alignment: .leading, spacing: 0) {
                    Text("Was der Charakter denkt und tut")
                        .font(.headline)
                        .padding(.horizontal, 12)
                        .padding(.vertical, 8)
                    ScrollViewReader { proxy in
                        ScrollView {
                            LazyVStack(alignment: .leading, spacing: 8) {
                                ForEach(Array(engine.rows.enumerated()), id: \.offset) { index, row in
                                    LogCard(row: row).id(index)
                                }
                            }
                            .padding(.horizontal, 10)
                            .padding(.bottom, 10)
                        }
                        .onChange(of: engine.rows.count) { _, count in
                            if count > 0 {
                                withAnimation(.easeOut(duration: 0.15)) {
                                    proxy.scrollTo(count - 1, anchor: .bottom)
                                }
                            }
                        }
                    }
                }
                .frame(minWidth: 400, maxWidth: .infinity)
            }

            Divider()

            // Steuerleiste
            HStack(spacing: 12) {
                Picker("Aufgabe", selection: $engine.taskId) {
                    ForEach(engine.tasks) { t in
                        Text(t.titel).tag(t.id)
                    }
                }
                .frame(width: 210)
                .disabled(engine.running)

                TextField("Aufgabentext", text: $engine.taskText)
                    .textFieldStyle(.roundedBorder)
                    .disabled(engine.running)

                Stepper("Max. Ticks: \(engine.maxTicks)", value: $engine.maxTicks, in: 2...200)
                    .frame(width: 160)
                    .disabled(engine.running)

                Picker("Modell", selection: $engine.modelId) {
                    ForEach(engine.models) { m in
                        Text(m.label).tag(m.id)
                    }
                }
                .frame(width: 160)
                .disabled(engine.running)

                Spacer()

                Button("Weltansicht") { engine.openWorldView() }
                    .help("Blender-Fenster mit dem Hof öffnen (nur zum Umherschauen)")

                Button(engine.running ? "Stopp" : "Start") {
                    if engine.running { engine.stop() } else { engine.start() }
                }
                .keyboardShortcut(.return, modifiers: [])
                .buttonStyle(.borderedProminent)
            }
            .padding(10)
        }
    }
}

struct LogCard: View {
    let row: LogRow

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 6) {
                Text("Tick \(row.tick)")
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(.secondary)
                Text(actionLine)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Spacer()
                if let lat = row.latency_s, lat > 0 {
                    Text(String(format: "%.1f s", lat))
                        .font(.caption)
                        .foregroundStyle(.tertiary)
                }
            }
            if let d = row.action.denken, !d.isEmpty {
                Text("💭 " + d).font(.callout).fixedSize(horizontal: false, vertical: true)
            }
            if let s = row.action.sagen, !s.isEmpty {
                Text("🗣 " + s).font(.callout).italic().fixedSize(horizontal: false, vertical: true)
            }
            if let m = row.result.message, !m.isEmpty {
                Text("→ " + m).font(.caption).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            if let e = row.error, !e.isEmpty {
                Text("Fehler: " + e).font(.caption).foregroundStyle(.red)
            }
        }
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 8).fill(Color(nsColor: .controlBackgroundColor)))
        .overlay(RoundedRectangle(cornerRadius: 8).stroke(Color(nsColor: .separatorColor).opacity(0.5)))
    }

    private var actionLine: String {
        var s = row.action.aktion ?? "?"
        if s == "gehen" || s == "drehen" {
            if let r = row.action.richtung_grad { s += " \(r)°" }
            if let d = row.action.dauer_s { s += String(format: " · %.1f s", d) }
        }
        if let z = row.action.ziel, !z.isEmpty { s += " · " + z }
        return s
    }
}
