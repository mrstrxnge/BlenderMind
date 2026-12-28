import SwiftUI

struct ContentView: View {
    @EnvironmentObject private var engine: Engine

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            VStack(alignment: .leading, spacing: 5) {
                Label("BlenderMind", systemImage: "cube.transparent")
                    .font(.largeTitle.bold())
                Text(Engine.versionLabel)
                    .font(.body.monospacedDigit())
                    .textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Text("Eine Welt für Lila und dich").font(.title2)
            Text("Öffne eine vertrauenswürdige .blend-Datei. Jeder Kartenpfad hat ein eigenes Profil. Änderungen kannst du im Baumodus als neue Version sichern.")
                .fixedSize(horizontal: false, vertical: true)
            Picker("Lokales Modell", selection: $engine.modelId) {
                ForEach(engine.models) { model in
                    Text(model.label).tag(model.id)
                }
            }
            .disabled(engine.running || engine.models.isEmpty)
            HStack {
                Button("Karte öffnen …", systemImage: "folder") { engine.chooseNative() }
                    .buttonStyle(.borderedProminent)
                    .keyboardShortcut(.defaultAction)
                    .disabled(engine.running || engine.models.isEmpty)
                if !engine.running {
                    Button("Modelle neu laden") { engine.loadConfig() }
                }
            }
            Divider()
            Text(engine.status)
                .foregroundStyle(.secondary)
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(32)
    }
}
