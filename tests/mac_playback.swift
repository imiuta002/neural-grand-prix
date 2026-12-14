// Use the Mac's media framework to load and seek each release, without
// opening a window, starting an audio device, or changing any user setting.
import Foundation
import AVFoundation
import CoreMedia

struct Report: Codable {
    let file: String
    let playable: Bool
    let duration: Double
    let width: Int
    let height: Int
    let fps: Float
    let frames: [Int]
}

enum Check: Error { case rejected(String) }

@main
struct MacPlayback {
    static func verify(_ folder: URL, _ name: String, _ width: Int, _ length: Int, _ positions: [Int], rate:Int32=24) async throws -> Report {
        let file = folder.appendingPathComponent(name)
        let asset = AVURLAsset(url: file, options: [AVURLAssetPreferPreciseDurationAndTimingKey: true])
        let playable = try await asset.load(.isPlayable)
        let duration = try await asset.load(.duration).seconds
        let tracks = try await asset.loadTracks(withMediaType: .video)
        let sounds = try await asset.loadTracks(withMediaType: .audio)
        guard playable, tracks.count == 1, sounds.count == 1, abs(duration - Double(length)/Double(rate)) < 0.002 else {
            throw Check.rejected("Track count or duration for \(name): \(duration)")
        }
        let track = tracks[0]
        let fps = try await track.load(.nominalFrameRate)
        let size = try await track.load(.naturalSize)
        guard abs(fps - Float(rate)) < 0.001, Int(size.width) == width, Int(size.height) == width*9/20 else {
            throw Check.rejected("Display dimensions or rate for \(name): \(size) at \(fps) fps")
        }
        let reader = AVAssetImageGenerator(asset: asset)
        reader.appliesPreferredTrackTransform = true
        reader.requestedTimeToleranceBefore = .zero
        reader.requestedTimeToleranceAfter = .zero
        var seen = [Int]()
        for frame in positions {
            let target = CMTime(value: Int64(frame-1), timescale: rate)
            let (photo, time) = try await reader.image(at: target)
            let shown = Int(round(time.seconds * Double(rate))) + 1
            guard shown == frame, photo.width == width, photo.height == width*9/20 else {
                throw Check.rejected("Frame \(frame) in \(name) landed on \(shown), \(photo.width)×\(photo.height)")
            }
            seen.append(shown)
        }
        print(name, width, duration, seen)
        return Report(file: name, playable: playable, duration: duration, width: width,
                      height: width*9/20, fps: fps, frames: seen)
    }
    static func main() async {
        do {
            let folder = URL(fileURLWithPath: CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "../output/AI大奖赛·赛道特别版", isDirectory: true)
            if CommandLine.arguments.contains("--cut") {
                let marks = [1,2,63,64,91,92,124,125,148,149,150,151,200,201,262,263,273,274]
                var cuts = [Report]()
                for name in ["test.mp4","native.mp4","../cutter-soft/test.mp4","webkit.mp4"] {
                    cuts.append(try await verify(folder,name,1920,274,marks))
                }
                let encoder = JSONEncoder()
                encoder.outputFormatting = [.prettyPrinted,.sortedKeys]
                try encoder.encode(cuts).write(to: folder.appendingPathComponent("mac.json"), options: .atomic)
                return
            }
            let markers = [1, 224, 253, 326, 421, 422, 428, 592, 896, 954, 1378, 1545, 1869, 2267, 2325, 2530, 2589, 2709, 2710, 2830, 2858, 2859, 2972, 3091]
            var results = [Report]()
            for (name,w) in [("AI大奖赛·高清.mp4",1920),("AI大奖赛·4K.mp4",3840),("AI大奖赛·4K无字幕.mp4",3840)] {
                results.append(try await verify(folder,name,w,3091,markers))
            }
            results.append(try await verify(folder,"AI大奖赛·熄灯发车.mp4",1920,282,[1,96,97,103,267,282]))
            results.append(try await verify(folder,"AI大奖赛·22秒夺冠.mp4",1920,526,[1,145,265,293,294,407,526]))
            for (name,w) in [("AI大奖赛·新机位25秒.mp4",1920),("AI大奖赛·新机位25秒·4K.mp4",3840)] {
                results.append(try await verify(folder,name,w,609,[1,35,64,93,129,176,202,273,317,412,459,522,568,609]))
            }
            results.append(try await verify(folder,"AI大奖赛·22秒导播剪辑4K.mp4",3840,526,[1,49,145,187,222,245,265,269,293,294,328,363,386,407,413,479,526]))
            results.append(try await verify(folder,"AI大奖赛·决胜弯四机位.mp4",3840,274,[1,60,61,82,101,111,148,149,150,184,186,197,236,263,269,274]))
            results.append(try await verify(folder,"AI大奖赛·前轮拆解4K.mp4",3840,375,[1,28,78,108,153,225,265,320,364,375]))
            results.append(try await verify(folder,"AI大奖赛·48秒一镜到底4K60.mp4",3840,2880,[1,26,66,120,121,122,319,397,481,721,871,1081,1261,1441,1538,1621,1801,2101,2346,2580,2581,2582,2821,2880], rate:60))
            let encoder = JSONEncoder()
            encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
            let destination = URL(fileURLWithPath: "build/quality/mac-playback.json")
            try FileManager.default.createDirectory(at: destination.deletingLastPathComponent(),withIntermediateDirectories:true)
            try encoder.encode(results).write(to: destination, options: .atomic)
        } catch {
            print("Mac playback check failed",error)
            exit(1)
        }
    }
}
