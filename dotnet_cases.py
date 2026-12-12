"""Bài dài (case study) bổ sung — nối vào SPEC["deeps"]. Schema: pocket-techkit/CONTENT_SCHEMA.md"""

from textwrap import dedent as _d


def _s(title, body):
	return [title, _d(body).strip()]


DEEPS = [
	# ------------------------------------------------------------------
	{
		"id": "cs_net_threadpool_starvation",
		"topic": "Async, Threading & Concurrency",
		"level": "adv",
		"title": "Case Study: ThreadPool starvation do sync-over-async lúc tải cao",
		"sections": [
			_s("1. Triệu chứng", """
				API ASP.NET Core (.NET 8) chạy ổn lúc tải thấp. Khi lượng request tăng (ví dụ minh hoạ: giờ cao điểm), p99 nhảy từ vài trăm ms lên hàng chục giây, CPU của pod chỉ khoảng 15-25%, DB và service downstream đều khoẻ. Health check đôi khi timeout. Thêm pod chỉ làm đỡ chút rồi lại tắc.
				Dấu hiệu kinh điển: CPU thấp nhưng latency cao, và độ trễ không tỉ lệ với việc DB chậm. Đó là thread bị chiếm mà không làm việc, không phải máy hết sức.
			"""),
			_s("2. Chẩn đoán", """
				Bước 1: `dotnet-counters monitor -n MyApi System.Runtime Microsoft.AspNetCore.Hosting`. Nhìn `ThreadPool Thread Count` (tăng dần), `ThreadPool Queue Length` (lớn và không về 0), `ThreadPool Completed Items Count` (đi ngang), `Monitor Lock Contention Count`.
				Bước 2: lấy stack. `dotnet-stack report -p <pid>` hoặc `dotnet-dump collect -p <pid>` rồi `dotnet-dump analyze`, chạy `clrstack -all` để thấy hàng chục thread cùng dừng ở `Task.Wait`, `GetAwaiter().GetResult()` hoặc `.Result` bên trong controller/service.
				Bước 3: `dotnet-trace collect --profile cpu-sampling` hoặc OpenTelemetry trace: span HTTP dài nhưng span DB ngắn, khoảng trống nằm ở thời gian chờ thread chứ không phải chờ I/O.
			"""),
			_s("3. Nguyên nhân gốc", """
				Một helper dùng `.Result` để gọi hàm async (ví dụ gọi HttpClient hoặc EF Core) từ code đồng bộ. Mỗi request giữ 1 worker thread đứng chờ. Khi số request đồng thời lớn hơn số thread đang có, queue của ThreadPool dài ra.
				ThreadPool chỉ bơm thêm thread rất chậm (cơ chế hill-climbing, thêm thread theo nhịp vài trăm ms chứ không bung hàng loạt). Trong lúc đó continuation của chính các hàm async mà thread đang chờ cũng nằm trong queue đó, nên không ai tiến lên được: thread chờ task, task chờ thread. Đây là starvation, gần với deadlock nhưng tự hết khi tải giảm.
				Lưu ý: ASP.NET Core không có SynchronizationContext nên không deadlock tuyệt đối như WinForms, nhưng vẫn starve.
			"""),
			_s("4. Phương án", """
				A) `ThreadPool.SetMinThreads(200, 200)`: cho pool tạo thread ngay không đợi hill-climbing. Nhanh, 1 dòng, nhưng chỉ giấu triệu chứng, mỗi thread tốn bộ nhớ stack và vẫn sập khi tải vượt ngưỡng mới.
				B) Sửa tận gốc: async toàn tuyến (`await`, `CancellationToken` xuống tận EF Core/HttpClient), bỏ `.Result`/`.Wait()`/`GetAwaiter().GetResult()`. Chi phí: sửa lan truyền chữ ký hàm (async viral), đụng nhiều file.
				C) Cô lập: chặn số request chạy đồng thời bằng rate limiter loại Concurrency hoặc `SemaphoreSlim` để load shedding, trả 503/429 sớm thay vì để queue dài vô hạn. Đây là phòng thủ, không thay cho B.
			"""),
			_s("5. Cách làm được chọn", """
				Chọn B là chính, A là cầu nối tạm trong lúc sửa, C là chốt chặn lâu dài. Thứ tự: (1) bật A với giá trị vừa phải để qua giờ cao điểm, ghi rõ đó là băng cứu thương; (2) tìm mọi chỗ gọi đồng bộ bằng code analyzer (VSTHRD002 của Microsoft.VisualStudio.Threading.Analyzers) hoặc grep `.Result`, `.Wait(`, `GetResult()`; (3) sửa từ hot path ra ngoài; (4) thêm analyzer vào CI để chặn tái phát.
				Chỗ thật sự không thể async (constructor, thư viện cũ): đẩy việc nạp dữ liệu ra khởi động qua `IHostedService`/`StartAsync`, hoặc dùng factory method async thay vì constructor.
			"""),
			_s("6. Rollout, rollback, đo lại", """
				Canary 1 pod trước. So sánh trước/sau bằng chính các counter ở mục 2: queue length về gần 0, thread count đi ngang rồi ổn định, p99 giảm. Chạy load test có kịch bản gần giờ cao điểm (k6/NBomber) với DB giả lập chậm thêm 100 ms để lộ chỗ còn chặn.
				Rollback: giữ cờ cấu hình để trả lại SetMinThreads cũ; mỗi PR chỉ sửa 1 nhóm hàm để dễ revert. Thêm alert theo `ThreadPool Queue Length` kéo dài và `ThreadPool Thread Count` tăng đều.
			"""),
			_s("7. Bài học và bẫy phỏng vấn", """
				Bẫy 1: trả lời "thêm CPU/pod". Sai vì CPU đang nhàn. Bẫy 2: "dùng `Task.Run` bọc lại cho async": chỉ chuyển việc chặn sang thread khác của cùng pool, không giải quyết gì và còn tốn thêm.
				Câu trả lời Staff: chẩn đoán bằng counters và stack trước khi sửa, phân biệt triệu chứng (SetMinThreads) với nguyên nhân (blocking), và nêu được vì sao async lan truyền thay vì che. Nhắc thêm `ConfigureAwait(false)` ở thư viện, không bắt buộc ở code ứng dụng ASP.NET Core.
			"""),
		],
		"diagram": """\
Request x N (nhieu hon so thread dang co)
   |  |  |  |
   v  v  v  v
+---------------------------+
| ThreadPool workers        |
| T1: .Result  (cho)  <--+  |
| T2: .Result  (cho)  <--+  |
| T3: .Result  (cho)  <--+  |
+------------|--------------+
             | continuation can thread de chay
             v
+---------------------------+
| Queue: [cont][cont][cont] |  <- dai ra, khong ai xu ly
+---------------------------+
CPU thap, latency cao = starvation""",
		"code": r"""// Xau (sync-over-async) - chiem 1 thread moi request
public Order Get(long id) => _repo.GetAsync(id).Result;

// Tot (.NET 8): async toan tuyen + CancellationToken
app.MapGet("/orders/{id:long}", async (long id, OrderService svc, CancellationToken ct) =>
	await svc.GetAsync(id, ct) is { } o ? Results.Ok(o) : Results.NotFound());

public sealed class OrderService(AppDb db)
{
	public Task<OrderDto?> GetAsync(long id, CancellationToken ct) =>
		db.Orders.AsNoTracking()
			.Where(o => o.Id == id)
			.Select(o => new OrderDto(o.Id, o.Total))
			.FirstOrDefaultAsync(ct);
}

// Chot chan: gioi han request dong thoi (.NET 7+)
builder.Services.AddRateLimiter(o => o.AddConcurrencyLimiter("api", c =>
{
	c.PermitLimit = 200;
	c.QueueLimit = 50;
}));

// Cau noi tam thoi (ghi ro la bang cuu thuong):
// ThreadPool.SetMinThreads(200, 200);

// Chan doan:
// dotnet-counters monitor -n MyApi System.Runtime
// dotnet-dump collect -p <pid> ; dotnet-dump analyze <file> -> clrstack -all
""",
		"qa_q": "Interviewer: ASP.NET Core không có SynchronizationContext, vậy `.Result` đâu gây deadlock. Tại sao vẫn sập production?",
		"qa_a": "Đúng, không deadlock tuyệt đối. Nhưng mỗi `.Result` giữ 1 worker thread đứng chờ, trong khi continuation cần chạy cũng cần 1 worker thread. Khi số thread đang chờ chạm số thread của pool, continuation nằm trong queue, pool chỉ thêm thread chậm theo hill-climbing, nên hệ thống chạy gần như tuần tự với độ trễ lớn: đó là starvation. Dấu hiệu phân biệt: CPU thấp, queue length cao, nhiều thread cùng stack ở Wait/Result. Cách sửa gốc là async toàn tuyến; SetMinThreads chỉ là cầu nối.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_net_memory_leak_loh_dump",
		"topic": "Memory, GC & Performance",
		"level": "adv",
		"title": "Case Study: Memory leak và phân mảnh LOH, đọc dump tìm GC root",
		"sections": [
			_s("1. Triệu chứng", """
				Pod .NET 8 chạy trong Kubernetes bị OOMKilled sau vài giờ đến vài ngày, bộ nhớ (working set) tăng dần như bậc thang và không bao giờ giảm. Restart xong lại sạch. Một số pod có CPU tăng vì GC Gen2 chạy dày.
				Phải phân biệt ngay hai bệnh khác nhau: leak thật (đối tượng còn bị tham chiếu) và phân mảnh/giữ chỗ LOH (đối tượng đã chết nhưng bộ nhớ chưa trả lại hệ điều hành hoặc không compact).
			"""),
			_s("2. Chẩn đoán", """
				Bước 1: `dotnet-counters monitor -n MyApi System.Runtime`. Xem `GC Heap Size`, `Gen 2 Size`, `LOH Size`, `Gen 2 GC Count`, `GC Committed Bytes`. Nếu Gen2 và LOH tăng đều dù GC Gen2 vẫn chạy: nghi leak thật. Nếu heap size dao động nhưng committed/working set cao: nghi phân mảnh hoặc cấu hình GC.
				Bước 2: `dotnet-gcdump collect -p <pid>` (nhẹ, chỉ đồ thị đối tượng) lấy 2 snapshot cách nhau vài giờ, so sánh loại nào tăng. Mở bằng Visual Studio hoặc PerfView.
				Bước 3: cần địa chỉ cụ thể thì `dotnet-dump collect` rồi `dotnet-dump analyze`: `dumpheap -stat` (thống kê kiểu), `dumpheap -stat -min 85000` (chỉ LOH), `dumpheap -mt <mt>` lấy địa chỉ, `gcroot <addr>` xem chuỗi tham chiếu giữ nó sống.
			"""),
			_s("3. Nguyên nhân gốc", """
				Ba thủ phạm gặp nhiều nhất. (a) Cache tĩnh không giới hạn: `static Dictionary<string, byte[]>` hoặc `MemoryCache` không đặt `SizeLimit`/expiration, key chứa dữ liệu không bị chặn (userId + query). gcroot chỉ ra một static field.
				(b) Đăng ký event/delegate rồi không huỷ: object ngắn hạn đăng ký vào event của singleton, singleton giữ tham chiếu mãi. gcroot chỉ ra danh sách invocation của event.
				(c) LOH: đối tượng từ 85.000 byte trở lên vào Large Object Heap, chỉ được dọn ở Gen2 và mặc định không compact. Pattern `new byte[n]` hoặc `MemoryStream` tăng dần cho mỗi request (export file, đọc body lớn) tạo nhiều lỗ trống kích thước khác nhau, heap phình dù không leak.
				Ngoài heap: `new HttpClient()` mỗi request không gây leak heap mà gây cạn socket (TIME_WAIT), đừng nhầm.
			"""),
			_s("4. Phương án", """
				A) Chỉ chỉnh GC: `GCSettings.LargeObjectHeapCompactionMode = GCLargeObjectHeapCompactionMode.CompactOnce` rồi `GC.Collect()` lúc ít tải, hoặc đổi Server/Workstation GC, đặt `DOTNET_GCHeapHardLimit`. Rẻ, nhưng không chữa leak và compact LOH tốn pause.
				B) Sửa mã: giới hạn cache (`SizeLimit` kèm `Size` trên mỗi entry, TTL), huỷ đăng ký event (`-=`/`IDisposable`) hoặc dùng weak event, thay buffer lớn bằng `ArrayPool<byte>.Shared` hoặc `RecyclableMemoryStream`, stream thay vì gom cả file vào RAM.
				C) Kiến trúc: đẩy cache lớn ra Redis/HybridCache có L2, đặt memory limit pod khớp heap hard limit, thêm worker recycle có kiểm soát. Tốn hạ tầng nhưng chặn vĩnh viễn một họ lỗi.
			"""),
			_s("5. Cách làm được chọn", """
				Chọn B làm gốc, C cho cache lớn, A chỉ để chặn cháy. Làm theo vòng: tái hiện bằng load test + `dotnet-counters`, lấy 2 gcdump, sửa đúng loại tăng nhiều nhất, đo lại. Không sửa nhiều thứ cùng lúc vì không biết cái nào có tác dụng.
				Chú ý .NET tôn trọng giới hạn container: khi có memory limit, mặc định heap hard limit khoảng 75% của limit. Đặt limit pod sát mà không chừa chỗ cho native/stack/thread sẽ bị OOMKilled dù managed heap chưa đầy.
			"""),
			_s("6. Rollout, rollback, đo lại", """
				Canary 1-2 pod, so sánh đường working set sau cùng khoảng thời gian chạy. Mục tiêu: Gen2 Size và LOH Size đi ngang thay vì bậc thang. Giữ dashboard `gc-heap-size`, `gen-2-gc-count`, `alloc-rate`, pause time.
				Rollback bằng revert image; cờ cấu hình cho SizeLimit để chỉnh không cần build lại. Tránh tắt cache hẳn vì sẽ dồn tải xuống DB.
			"""),
			_s("7. Bài học và bẫy phỏng vấn", """
				Bẫy: "gọi `GC.Collect()` định kỳ": che triệu chứng, làm pause nặng và không xử lý root còn sống. Bẫy: nhầm Gen0 tăng với leak; chỉ Gen2/LOH tăng bền vững mới đáng ngờ.
				Staff phải nói được: đọc `gcroot` để ra chuỗi giữ sống, biết ngưỡng 85.000 byte, biết LOH không compact mặc định, và phân biệt leak với phân mảnh. Luôn nêu cách chặn tái phát: SizeLimit mặc định, alert theo xu hướng, test soak dài.
			"""),
		],
		"diagram": """\
Heap (managed)
+----------------------------------------+
| Gen0 | Gen1 | Gen2          | LOH      |
+----------------------------------------+
                  ^               ^
                  | gcroot        | >= 85.000 byte
                  |               | khong compact
 static Dictionary<..>            | mac dinh
 event Handler list ----+         v
 singleton cache        |   [##]  [###]  [#]
                        |   lo trong kich thuoc
                        |   khac nhau = phan manh
Root song => GC khong the don""",
		"code": r"""// .NET 8 - cache co gioi han thay cho static Dictionary
builder.Services.AddMemoryCache(o => o.SizeLimit = 10_000); // don vi tu dinh nghia

public sealed class ReportCache(IMemoryCache cache)
{
	public async Task<byte[]> GetAsync(string key, Func<Task<byte[]>> make)
	{
		if (cache.TryGetValue(key, out byte[]? hit) && hit is not null) return hit;
		var data = await make();
		cache.Set(key, data, new MemoryCacheEntryOptions
		{
			Size = 1,                                  // bat buoc khi co SizeLimit
			AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(10),
		});
		return data;
	}
}

// Buffer lon: muon tu pool thay vi new byte[]
var buf = ArrayPool<byte>.Shared.Rent(1 << 20);
try { /* doc/ghi */ }
finally { ArrayPool<byte>.Shared.Return(buf); }

// Chan doan:
// dotnet-counters monitor -n MyApi System.Runtime
// dotnet-gcdump collect -p <pid>
// dotnet-dump analyze <dump> -> dumpheap -stat -min 85000 ; gcroot <addr>
""",
		"qa_q": "Interviewer: Gen2 Size tăng nhưng `gcroot` của vài object chỉ ra cùng một static field. Bạn xác nhận đó là leak, và làm gì tiếp để không tái phát?",
		"qa_a": "Static field giữ tham chiếu nên GC không thể thu hồi, đó là leak theo nghĩa logic dù không phải lỗi bộ nhớ native. Tôi xác nhận bằng 2 gcdump cách nhau và loại có số lượng tăng đều. Sửa: thay bằng cache có SizeLimit và TTL (hoặc HybridCache với L2), key có chặn cardinality. Chặn tái phát: giá trị mặc định an toàn trong thư viện cache nội bộ, test soak chạy dài trong CI/staging, alert trên xu hướng Gen2 Size và LOH Size chứ không chỉ ngưỡng tuyệt đối, và code review chặn `static Dictionary` mutable.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_net_ef_tracking_oom_bulk",
		"topic": "EF Core & Data Access",
		"level": "adv",
		"title": "Case Study: EF Core job export OOM và bulk update 5 triệu dòng",
		"sections": [
			_s("1. Triệu chứng", """
				Một job đêm (EF Core 8) xuất báo cáo và cập nhật trạng thái đơn hàng cũ. Job chạy chậm dần theo thời gian, memory tăng tuyến tính rồi pod bị OOMKilled giữa chừng. Cùng lúc, API đọc đơn hàng có endpoint chạy hàng trăm query nhỏ cho một trang danh sách.
				Hai bệnh khác nhau trong cùng một DbContext: (1) N+1 và cartesian explosion ở đường đọc, (2) tracking cả triệu entity ở đường batch.
			"""),
			_s("2. Chẩn đoán", """
				Bật log truy vấn: `optionsBuilder.LogTo(Console.WriteLine, LogLevel.Information)` (dev; chỉ thêm `EnableSensitiveDataLogging()` khi cần giá trị tham số và không ở production). Trên production dùng OpenTelemetry (EntityFrameworkCore instrumentation) hoặc category `Microsoft.EntityFrameworkCore.Database.Command` ở mức Information để đếm số lệnh mỗi request: trang danh sách bắn 1 + N câu.
				Với query trả quá nhiều dòng, `query.ToQueryString()` xem SQL thật rồi chạy EXPLAIN trên DB. Hai `Include` collection trong một query sinh JOIN nhân tích, dòng trả về lớn gấp bội.
				Với OOM: `dotnet-counters` thấy Gen2/LOH tăng đều; `dotnet-gcdump` hoặc `dumpheap -stat` cho thấy hàng triệu entity cùng `InternalEntityEntry` do ChangeTracker giữ.
			"""),
			_s("3. Nguyên nhân gốc", """
				N+1: `foreach (var o in orders) { o.Items }` bật lazy loading hoặc gọi query trong vòng lặp. Mỗi vòng là 1 round trip.
				Cartesian: `Include(o => o.Items).Include(o => o.Payments)` trong một query đơn: số dòng = Items x Payments cho mỗi đơn.
				Tracking: `ToListAsync()` toàn bảng với tracking mặc định. Mỗi entity có thêm một `InternalEntityEntry` kèm snapshot giá trị gốc; ChangeTracker giữ chúng đến khi DbContext chết. Nếu gọi `SaveChanges` theo lô trên cùng context, mỗi lần lại phải quét toàn bộ entry đang theo dõi, tổng chi phí tăng gần bình phương.
			"""),
			_s("4. Phương án", """
				A) Giữ code, tăng RAM pod và chia job thành nhiều lần chạy nhỏ theo ngày. Nhanh, nhưng chi phí tăng và vẫn là O(n) bộ nhớ.
				B) Tối ưu theo mẫu EF: đọc bằng `AsNoTracking()` + `Select` projection, tránh `Include` thừa; collection lớn dùng `AsSplitQuery()` (EF 5+) hoặc truy vấn riêng theo batch Id; batch ghi: `ChangeTracker.Clear()` sau mỗi lô, hoặc `AutoDetectChangesEnabled = false` khi chèn lô lớn.
				C) Đẩy việc xuống DB: `ExecuteUpdateAsync` và `ExecuteDeleteAsync` (EF Core 7+) cho cập nhật/xoá hàng loạt, không nạp entity. Giới hạn: bỏ qua ChangeTracker, interceptor `SaveChanges` (audit, soft delete) không chạy, concurrency token không tự kiểm.
			"""),
			_s("5. Cách làm được chọn", """
				Đường đọc: projection DTO + `AsNoTracking` + `AsSplitQuery` cho collection (hoặc phân trang keyset, không OFFSET lớn). Đường export: stream bằng `AsAsyncEnumerable()` với `AsNoTracking`, ghi file theo dòng, không gom List.
				Đường cập nhật: `ExecuteUpdateAsync` theo lô Id (ví dụ mỗi lô vài nghìn dòng theo khoá chính tăng dần) để giữ transaction ngắn, giảm khoá và không làm phình log giao dịch. Với bảng cần audit, ghi audit bằng trigger DB hoặc câu INSERT ... SELECT trong cùng transaction thay vì dựa vào interceptor.
			"""),
			_s("6. Rollout, rollback, đo lại", """
				Đo trước/sau: số lệnh SQL mỗi request (kỳ vọng từ 1+N về 1-2), thời gian job, peak RSS, số dòng bị khoá (theo wait events của DB). Chạy trên bản sao dữ liệu lớn ở staging, so sánh kết quả cuối bằng checksum/đếm theo trạng thái.
				Rollback: giữ cờ feature để chọn đường cũ; lô nhỏ và idempotent (điều kiện WHERE Status = old) nên chạy lại an toàn nếu bị ngắt giữa chừng.
			"""),
			_s("7. Bài học và bẫy phỏng vấn", """
				Bẫy: kết luận "EF chậm, bỏ sang Dapper". Thường lỗi nằm ở cách dùng (tracking, Include, vòng lặp). Dapper/SQL tay hợp lý cho hot path đã đo.
				Staff nêu được: ExecuteUpdate là bulk nhưng bỏ qua tracker và interceptor; AsSplitQuery đổi cartesian lấy nhiều round trip và có thể không nhất quán nếu dữ liệu đổi giữa các query; lô theo khoá chính để tiến trình có thể resume.
			"""),
		],
		"diagram": """\
Truoc:                       Sau:
 ToListAsync (tracking)      AsAsyncEnumerable + NoTracking
   |                            |
   v                            v
+------------------+        +------------------+
| ChangeTracker    |        | doc tung dong    |
| N x EntityEntry  | OOM    | ghi file/stream  |
+------------------+        +------------------+

Cap nhat hang loat:
 SELECT all -> foreach -> SaveChanges   (cham, ton RAM)
 UPDATE .. WHERE Id BETWEEN a AND b  (ExecuteUpdateAsync,
                                       lo nho, resume duoc)""",
		"code": r"""// EF Core 8
// 1) Doc: projection + no tracking + split cho collection
var page = await db.Orders.AsNoTracking()
	.Where(o => o.CustomerId == cid)
	.OrderBy(o => o.Id)
	.Select(o => new OrderRow(o.Id, o.Total, o.Items.Count))
	.Take(50)
	.ToListAsync(ct);

var withItems = await db.Orders.AsNoTracking()
	.Include(o => o.Items).Include(o => o.Payments)
	.AsSplitQuery()
	.Where(o => o.Id == id)
	.SingleAsync(ct);

// 2) Export streaming
await foreach (var r in db.Orders.AsNoTracking()
	.Where(o => o.CreatedAt < cutoff)
	.AsAsyncEnumerable().WithCancellation(ct))
{
	await writer.WriteLineAsync($"{r.Id},{r.Total}");
}

// 3) Bulk theo lo, idempotent (EF Core 7+)
long last = 0;
while (last <= maxId)
{
	var next = last + 5_000;
	var n = await db.Orders
		.Where(o => o.Id > last && o.Id <= next && o.Status == OrderStatus.Open && o.CreatedAt < cutoff)
		.ExecuteUpdateAsync(s => s.SetProperty(o => o.Status, OrderStatus.Archived), ct);
	last = next;
}
""",
		"qa_q": "Interviewer: `ExecuteUpdateAsync` nhanh thế, sao không dùng cho mọi cập nhật? Nó làm hỏng điều gì khi hệ thống có audit và optimistic concurrency?",
		"qa_a": "Nó sinh một UPDATE thẳng xuống DB, không nạp entity nên bỏ qua ChangeTracker: SaveChangesInterceptor, audit/soft-delete dựa trên tracker và các value generator không chạy, còn RowVersion không được tự so sánh. Nếu cần các hành vi đó tôi phải đặt chúng vào SQL (cập nhật cột UpdatedAt trong SetProperty, thêm điều kiện RowVersion vào WHERE) hoặc dùng trigger/ghi audit riêng cùng transaction. Cho thao tác nghiệp vụ đơn lẻ có validate thì vẫn nạp entity và SaveChanges; ExecuteUpdate dành cho bulk và các cập nhật có điều kiện nguyên tử.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_net_outbox_inbox_poison_dlq",
		"topic": "Distributed: Outbox/Inbox/Saga/MQ",
		"level": "adv",
		"title": "Case Study: Outbox/Inbox với MassTransit, consumer idempotent và poison message",
		"sections": [
			_s("1. Triệu chứng", """
				Hệ thống đặt hàng (.NET 8, MassTransit 8, RabbitMQ, PostgreSQL). Ba sự cố lặp đi lặp lại: (1) đơn lưu DB thành công nhưng event `OrderPlaced` không được phát (service chết giữa chừng), kho không trừ; (2) khách nhận hai email xác nhận và bị tính hai lần phí vì broker giao lại message; (3) một message JSON hỏng làm consumer ném lỗi liên tục, hàng đợi bị kẹt và log ngập.
				Cả ba đều là hệ quả của at-least-once delivery: broker có thể giao lại, và việc ghi DB cộng gửi message không nằm trong một transaction.
			"""),
			_s("2. Chẩn đoán", """
				Tìm khoảng hở dual-write: trong handler, `SaveChangesAsync()` rồi `Publish()` là hai việc riêng; kiểm tra bằng cách kill pod giữa hai dòng. Dùng OpenTelemetry trace (MassTransit có instrumentation, truyền `traceparent` trong header) để thấy span publish thiếu sau span ghi DB.
				Với trùng lặp: đối chiếu `MessageId` trên các lần xử lý và cờ `Redelivered` của RabbitMQ; tìm consumer có tác dụng phụ (gửi email, trừ tiền) trước khi ack. Với message kẹt: xem queue `*_error` và header `MT-Fault-*`, đếm số lần retry trong log.
			"""),
			_s("3. Nguyên nhân gốc", """
				(1) Dual-write: không có tính nguyên tử giữa DB và broker; commit xong mà publish thất bại thì mất event, publish xong mà commit rollback thì có event ma.
				(2) At-least-once: consumer ack sau khi xử lý; nếu timeout/ngắt kết nối trước ack, broker giao lại. Consumer không idempotent thì tác dụng phụ lặp lại.
				(3) Poison message: lỗi không bao giờ tự hết (deserialize, dữ liệu sai) mà vẫn bị retry vô hạn hoặc retry ngay lập tức, chiếm consumer và làm nghẽn các message tốt phía sau.
			"""),
			_s("4. Phương án", """
				A) Transactional Outbox tự cài: bảng `OutboxMessages` ghi trong cùng transaction với nghiệp vụ, worker quét và publish rồi đánh dấu đã gửi. Hoạt động với mọi broker, nhưng phải tự lo polling, khoá, dọn dẹp, thứ tự.
				B) MassTransit Entity Framework Outbox (v8): `AddEntityFrameworkOutbox<DbContext>` với `UseBusOutbox()` cho publish ngoài consumer, và inbox (bảng InboxState) chống xử lý trùng theo MessageId trong consumer. Ít code, đã được kiểm chứng; ràng buộc vào MassTransit và EF.
				C) Idempotency tự quản bằng bảng `ProcessedMessages` có khoá duy nhất (ConsumerId, MessageId) và chèn trước tác dụng phụ trong cùng transaction. Linh hoạt, nhưng phải tự bảo đảm mọi tác dụng phụ nằm trong cùng transaction hoặc tự idempotent.
			"""),
			_s("5. Cách làm được chọn", """
				Chọn B. Publish từ API/handler đi qua bus outbox (ghi vào bảng cùng transaction với dữ liệu nghiệp vụ, delivery service gửi sau). Trong consumer dùng outbox ở endpoint (qua `AddConfigureEndpointsCallback` gọi `UseEntityFrameworkOutbox<AppDb>`), vừa dedupe qua inbox vừa giữ message gửi đi cho tới khi transaction commit. Đặt `DuplicateDetectionWindow` phù hợp thời gian redelivery tối đa.
				Poison: `UseMessageRetry` với backoff tăng dần cho lỗi thoáng qua, `Ignore<>` các lỗi không thể retry (validation, JSON), sau khi hết retry message sang `<queue>_error` để người vận hành xem và replay có kiểm soát. Có thể thêm `UseDelayedRedelivery` nếu transport hỗ trợ delay (chưa xác minh chi tiết cho từng broker, kiểm tra tài liệu của phiên bản bạn dùng).
				Với tác dụng phụ ra ngoài (email, cổng thanh toán): truyền idempotency key (ví dụ MessageId) sang bên kia.
			"""),
			_s("6. Rollout, rollback, đo lại", """
				Thêm bảng outbox/inbox bằng migration trước, bật bus outbox sau (expand/contract). Theo dõi độ trễ outbox (thời gian từ ghi tới gửi), số message ở `_error`, số duplicate bị inbox loại. Chạy kịch bản chaos: kill pod giữa commit và publish, ngắt mạng broker, gửi message hỏng; kỳ vọng không mất event, không trùng tác dụng phụ.
				Rollback: giữ đường publish trực tiếp sau cờ; bảng outbox vẫn còn để drain.
			"""),
			_s("7. Bài học và bẫy phỏng vấn", """
				Bẫy: "exactly-once delivery". Thực tế là at-least-once cộng consumer idempotent để đạt exactly-once effect. Bẫy: bọc publish trong try/catch sau SaveChanges rồi tưởng đủ an toàn. Staff nêu được hạn chế: outbox làm tăng độ trễ, thứ tự chỉ đảm bảo trong phạm vi nhất định, bảng outbox/inbox cần dọn, DLQ cần quy trình xử lý chứ không phải bãi rác.
			"""),
		],
		"diagram": """\
 API/Handler
  |  1 transaction: [Order] + [OutboxMessage]
  v
+----------+   2 poll/delivery   +----------+
| Postgres |-------------------->| RabbitMQ |
+----------+                     +----+-----+
      ^                               | 3 deliver (>=1 lan)
      |                               v
      |  InboxState (MessageId)  +----------+
      +--------------------------| Consumer |
        4 dedupe + side effects  +----+-----+
                                      | het retry
                                      v
                                 queue_error (DLQ)""",
		"code": r"""// MassTransit 8 + EF Core 8 + RabbitMQ
builder.Services.AddMassTransit(x =>
{
	x.AddEntityFrameworkOutbox<AppDb>(o =>
	{
		o.UsePostgres();
		o.UseBusOutbox();                       // publish ngoai consumer qua outbox
		o.DuplicateDetectionWindow = TimeSpan.FromMinutes(30);
	});

	x.AddConsumer<ReserveStockConsumer>();
	x.AddConfigureEndpointsCallback((context, name, cfg) =>
	{
		cfg.UseMessageRetry(r =>
		{
			r.Ignore<JsonException>();
			r.Ignore<ValidationException>();
			r.Exponential(5, TimeSpan.FromSeconds(1), TimeSpan.FromMinutes(1), TimeSpan.FromSeconds(5));
		});
		cfg.UseEntityFrameworkOutbox<AppDb>(context);   // inbox + outbox cho consumer
	});

	x.UsingRabbitMq((ctx, cfg) =>
	{
		cfg.Host("rabbitmq://localhost");
		cfg.ConfigureEndpoints(ctx);
	});
});

// DbContext.OnModelCreating
// modelBuilder.AddInboxStateEntity();
// modelBuilder.AddOutboxMessageEntity();
// modelBuilder.AddOutboxStateEntity();

public sealed class ReserveStockConsumer(AppDb db) : IConsumer<OrderPlaced>
{
	public async Task Consume(ConsumeContext<OrderPlaced> ctx)
	{
		var n = await db.Stock.Where(s => s.Sku == ctx.Message.Sku && s.Qty >= ctx.Message.Qty)
			.ExecuteUpdateAsync(s => s.SetProperty(p => p.Qty, p => p.Qty - ctx.Message.Qty), ctx.CancellationToken);
		if (n == 0) await ctx.Publish(new StockRejected(ctx.Message.OrderId));
		else await ctx.Publish(new StockReserved(ctx.Message.OrderId));
	}
}
""",
		"qa_q": "Interviewer: Outbox đã có rồi, sao consumer vẫn phải idempotent? Inbox của MassTransit có đủ thay thế idempotency nghiệp vụ không?",
		"qa_a": "Outbox giải quyết phía gửi (không mất event); phía nhận vẫn at-least-once nên cùng MessageId có thể tới nhiều lần. Inbox chống trùng trong cửa sổ DuplicateDetectionWindow và chỉ khi tác dụng phụ nằm trong cùng transaction với inbox. Hết cửa sổ, hoặc khi tác dụng phụ ra ngoài DB (email, cổng thanh toán), inbox không bảo vệ được. Vì vậy tôi vẫn thiết kế thao tác idempotent tự nhiên (UPDATE có điều kiện, khoá duy nhất theo khoá nghiệp vụ) và truyền idempotency key sang hệ thống ngoài. Inbox là lớp giảm trùng, không phải bằng chứng đúng.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_net_saga_checkout_compensation",
		"topic": "Distributed: Outbox/Inbox/Saga/MQ",
		"level": "adv",
		"title": "Case Study: Saga checkout với compensation, timeout và concurrency",
		"sections": [
			_s("1. Triệu chứng", """
				Luồng đặt hàng đi qua Order, Inventory, Payment, Shipping (mỗi service một DB). Sau khi tách microservice, phát sinh: đơn kẹt trạng thái `Pending` hàng giờ, hàng bị giữ chỗ nhưng thanh toán thất bại, khách bị trừ tiền mà đơn bị huỷ, và đôi khi cùng một đơn nhận hai kết quả mâu thuẫn (Payment OK và Payment Timeout gần như cùng lúc).
				Không có transaction phân tán nên tính nhất quán phải được làm bằng quy trình có trạng thái.
			"""),
			_s("2. Chẩn đoán", """
				Dựng bản đồ trạng thái từ trace: dùng OpenTelemetry với `CorrelationId` = OrderId xuyên suốt các service, truy theo từng đơn kẹt. Truy vấn bảng trạng thái của saga: nhóm theo `CurrentState` và tuổi (`now - UpdatedAt`) để thấy đơn kẹt ở bước nào.
				Đọc log xung đột đồng thời (DbUpdateConcurrencyException) và trùng sự kiện. Kiểm tra từng bước có "hoàn tác" tương ứng chưa: ai trả lại hàng nếu Payment thất bại? ai hoàn tiền nếu Shipping từ chối?
			"""),
			_s("3. Nguyên nhân gốc", """
				Choreography thuần (mỗi service phản ứng event của service khác) khiến luồng nghiệp vụ nằm rải rác, không ai sở hữu trạng thái tổng và không ai chịu trách nhiệm timeout. Thiếu compensation: bước sau thất bại không kích hoạt hoàn tác bước trước. Thiếu timeout: một service không trả lời thì đơn đứng vĩnh viễn. Và race: event thanh toán và event timeout cùng đến, saga xử lý hai nhánh trên bản sao trạng thái cũ.
			"""),
			_s("4. Phương án", """
				A) Choreography có kỷ luật: mỗi service có event thành công và thất bại, bước trước lắng nghe thất bại để hoàn tác. Ít thành phần, nhưng luồng khó theo dõi, vòng phụ thuộc, khó thêm bước.
				B) Orchestration bằng state machine (MassTransit `MassTransitStateMachine<OrderState>`): một saga giữ trạng thái đơn, ra lệnh từng bước, nắm timeout và compensation. Dễ quan sát và test; thêm một thành phần cần vận hành và nguy cơ trở thành nơi tập trung logic.
				C) Process manager tự viết với bảng trạng thái + Hangfire/Quartz: toàn quyền, nhưng tự gánh correlation, concurrency và độ tin cậy mà framework đã có.
			"""),
			_s("5. Cách làm được chọn", """
				Chọn B cho luồng checkout (nhiều bước, có tiền). Trạng thái: Submitted -> StockReserved -> Paid -> Shipped, kèm nhánh Failed/Compensating. Mỗi bước có lệnh bù đối ứng: ReleaseStock, RefundPayment. Compensation phải idempotent và luôn thử lại được, vì không có bước bù của bù.
				Timeout dùng `Schedule` của MassTransit: khi vào trạng thái chờ thanh toán lên lịch `PaymentTimeoutExpired`, khi Paid thì `Unschedule`. Xử lý race bằng cách chỉ chấp nhận sự kiện hợp lệ ở trạng thái hiện tại (`During(AwaitingPayment, ...)`), sự kiện muộn ở trạng thái khác bị bỏ qua hoặc ghi nhận để hoàn tiền.
				Lưu saga bằng EF Core với `ConcurrencyMode.Optimistic` và cột phiên bản hàng (RowVersion, tuỳ provider) để hai event đồng thời không ghi đè nhau; retry sẽ đọc trạng thái mới.
			"""),
			_s("6. Rollout, rollback, đo lại", """
				Chạy song song một thời gian: saga mới chỉ nhận một phần lưu lượng (theo hash OrderId), so sánh kết quả cuối với luồng cũ. Chỉ số: số đơn theo từng state, tuổi lớn nhất của đơn chưa kết thúc, tỉ lệ compensation, số lần xung đột concurrency, số lệnh bù thất bại (cần cảnh báo người).
				Rollback: đơn đang chạy của saga mới vẫn hoàn tất bằng saga mới, đơn mới chuyển về luồng cũ bằng cờ. Phiên bản hoá hợp đồng event, không đổi nghĩa trường đã có.
			"""),
			_s("7. Bài học và bẫy phỏng vấn", """
				Bẫy: "dùng 2PC/MSDTC cho gọn". Không phù hợp khi service độc lập, broker, thời gian dài. Bẫy: quên rằng compensation không phải rollback: tiền đã thu phải hoàn thật, email đã gửi không rút lại được, nên có thể cần bước bù ngữ nghĩa (gửi email đính chính).
				Staff nêu: chọn orchestration cho luồng phức tạp, choreography cho phản ứng đơn giản; saga phải có timeout, idempotent, quan sát được, và có cửa thủ công cho ca không tự bù được.
			"""),
		],
		"diagram": """\
 Submit --> [Saga: OrderState] ------------------+
              | ReserveStock                      |
              v                                   |
         StockReserved --fail--> Failed           |
              | TakePayment    (ReleaseStock)     |
              v                                   |
        AwaitingPayment --timeout--> Compensating |
              | ok                   ReleaseStock |
              v                      Cancel       |
            Paid --ship fail--> RefundPayment ----+
              |
              v
           Shipped""",
		"code": r"""// MassTransit 8 - rut gon, y tuong state machine
public class OrderState : SagaStateMachineInstance
{
	public Guid CorrelationId { get; set; }
	public string CurrentState { get; set; } = "";
	public Guid? PaymentTimeoutTokenId { get; set; }
	public byte[] RowVersion { get; set; } = [];   // kieu cot phu thuoc provider
}

public class OrderStateMachine : MassTransitStateMachine<OrderState>
{
	public State AwaitingPayment { get; private set; } = null!;
	public State Paid { get; private set; } = null!;
	public State Cancelled { get; private set; } = null!;

	public Event<OrderSubmitted> Submitted { get; private set; } = null!;
	public Event<PaymentCaptured> PaymentOk { get; private set; } = null!;
	public Schedule<OrderState, PaymentTimeoutExpired> PaymentTimeout { get; private set; } = null!;

	public OrderStateMachine()
	{
		InstanceState(x => x.CurrentState);
		Event(() => Submitted, e => e.CorrelateById(m => m.Message.OrderId));
		Event(() => PaymentOk, e => e.CorrelateById(m => m.Message.OrderId));
		Schedule(() => PaymentTimeout, x => x.PaymentTimeoutTokenId, s =>
		{
			s.Delay = TimeSpan.FromMinutes(15);
			s.Received = r => r.CorrelateById(m => m.Message.OrderId);
		});

		Initially(When(Submitted)
			.Schedule(PaymentTimeout, ctx => new PaymentTimeoutExpired(ctx.Saga.CorrelationId))
			.TransitionTo(AwaitingPayment));

		During(AwaitingPayment,
			When(PaymentOk).Unschedule(PaymentTimeout).TransitionTo(Paid),
			When(PaymentTimeout.Received)
				.Publish(ctx => new ReleaseStock(ctx.Saga.CorrelationId))
				.TransitionTo(Cancelled));
	}
}

// Dang ky saga voi optimistic concurrency (EF Core)
// x.AddSagaStateMachine<OrderStateMachine, OrderState>()
//  .EntityFrameworkRepository(r => { r.ConcurrencyMode = ConcurrencyMode.Optimistic; r.ExistingDbContext<AppDb>(); });
""",
		"qa_q": "Interviewer: PaymentCaptured và PaymentTimeoutExpired tới gần như cùng lúc. Saga của bạn xử lý thế nào để không vừa hoàn kho vừa giao hàng?",
		"qa_a": "Hai điều. Thứ nhất, mỗi event chỉ hợp lệ ở một số trạng thái: trong AwaitingPayment cả hai đều được nhận, nhưng sau khi một cái chuyển trạng thái sang Paid hoặc Cancelled thì cái còn lại tới ở trạng thái khác sẽ bị bỏ qua (hoặc ghi nhận cho đối soát). Thứ hai, hai message xử lý đồng thời trên cùng instance được bảo vệ bằng optimistic concurrency (RowVersion): người ghi sau thất bại, retry đọc trạng thái mới và rơi vào nhánh bỏ qua. Trường hợp thanh toán đến sau khi đã huỷ thì bước bù là hoàn tiền, nên cần nhánh rõ ràng cho nó và cảnh báo nếu hoàn thất bại.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_net_flash_sale_oversell_hot_row",
		"topic": "Locking, Oversell & Idempotency",
		"level": "adv",
		"title": "Case Study: Flash sale oversell và hot row, chọn atomic UPDATE hay Redis",
		"sections": [
			_s("1. Triệu chứng", """
				Đợt flash sale 1 SKU, tồn kho 500. Sau sự kiện: 540 đơn được xác nhận (oversell), vài khách bị tính tiền hai lần do bấm lại, và trong 30 giây đầu DB báo timeout, deadlock rải rác, p99 API tăng vọt. Nghiệp vụ không cho phép bán lố, số liệu là ví dụ minh hoạ.
			"""),
			_s("2. Chẩn đoán", """
				Đọc code đường đặt hàng: `var p = await db.Products.FindAsync(id); if (p.Stock >= qty) { p.Stock -= qty; await db.SaveChangesAsync(); }`. Đó là check-then-act: hai request cùng đọc Stock = 1 rồi cùng trừ.
				Với đột biến độ trễ: bảng wait events/lock của DB (ví dụ pg_stat_activity, pg_locks với PostgreSQL hoặc sys.dm_tran_locks với SQL Server) cho thấy hàng chục transaction xếp hàng chờ khoá cùng một hàng. EF log có `DbUpdateConcurrencyException` hoặc lỗi deadlock (SQLSTATE 40P01 trên PostgreSQL, lỗi 1205 trên SQL Server). Với bấm lại: tìm nhiều đơn cùng user trong vài giây, không có idempotency key.
			"""),
			_s("3. Nguyên nhân gốc", """
				(1) Kiểm rồi ghi tách rời: không có tính nguyên tử, đọc cũ. (2) Mọi request cạnh tranh một hàng duy nhất (hot row): dù sửa đúng, thông lượng cập nhật hàng đó bị giới hạn vì DB tuần tự hoá khoá hàng. (3) Thứ tự lấy khoá không nhất quán giữa các luồng (trừ kho rồi ghi đơn, hoặc ngược lại) gây deadlock. (4) Client retry không có khoá idempotency tạo đơn trùng.
			"""),
			_s("4. Phương án", """
				A) Optimistic concurrency: `RowVersion` (cột `[Timestamp]`/`IsRowVersion()`), bắt `DbUpdateConcurrencyException` rồi retry. Đúng, nhưng với tranh chấp cao phần lớn request thất bại và retry, lãng phí và tăng tải.
				B) Atomic UPDATE có điều kiện: `ExecuteUpdateAsync(s => s.SetProperty(p => p.Stock, p => p.Stock - qty))` với `Where(p => p.Id == id && p.Stock >= qty)`, kiểm số dòng bị ảnh hưởng. Một câu lệnh, không race, không cần retry. Còn bị giới hạn thông lượng của hot row.
				C) Redis (DECR/Lua hoặc khoá phân tán) làm cổng trước: loại sớm request vượt tồn kho. Rất nhanh, nhưng Redis không phải nguồn sự thật: khoá có TTL có thể hết hạn giữa chừng, mất node có thể mất trạng thái. Chỉ dùng như bộ lọc, DB vẫn quyết định cuối cùng.
				D) Chia tồn kho thành N bucket (nhiều hàng) hoặc hàng đợi tuần tự theo SKU để giảm tranh chấp.
			"""),
			_s("5. Cách làm được chọn", """
				Kết hợp: C (cổng Redis Lua DECR, trả hết hàng sớm, không giữ khoá) + B (nguồn sự thật nguyên tử trong DB) + khoá duy nhất `(UserId, IdempotencyKey)` trên bảng đơn để chặn trùng. Nếu một SKU vẫn quá nóng thì thêm D (chia bucket).
				Trong transaction: INSERT đơn (khoá duy nhất bắt trùng) rồi UPDATE kho có điều kiện; nếu `RowsAffected == 0` thì rollback và trả "hết hàng". Luôn lấy khoá theo cùng thứ tự (ví dụ OrderBy Id khi trừ nhiều SKU) để tránh deadlock. Khi Redis và DB lệch (Redis trừ nhưng DB từ chối), hoàn lại Redis bằng job đối soát định kỳ.
			"""),
			_s("6. Rollout, rollback, đo lại", """
				Load test với số request lớn hơn tồn kho nhiều lần: kiểm tra số đơn thành công đúng bằng tồn kho, không âm. Quan sát thời gian chờ khoá, tỉ lệ deadlock, p99, tỉ lệ bị Redis loại sớm. Bật dần bằng cờ feature theo SKU. Rollback bằng cờ, nhưng giữ khoá duy nhất vì nó an toàn.
				Đối soát sau sự kiện: tổng đơn thành công + tồn còn = tồn ban đầu.
			"""),
			_s("7. Bài học và bẫy phỏng vấn", """
				Bẫy: dùng `lock` trong C# hoặc `SemaphoreSlim` mức process. Chỉ đúng trong 1 instance; nhiều pod là vô nghĩa. Bẫy: coi Redis lock là chân lý (hết TTL, GC pause, fencing token). Câu trả lời Staff: để DB làm trọng tài bằng câu lệnh nguyên tử, dùng cache làm lớp lọc, bảo đảm idempotency, nêu được giới hạn hot row và cách chia nhỏ.
			"""),
		],
		"diagram": """\
 Client --(Idempotency-Key)--> API
                                |
          1. Redis Lua DECR     v
         (loc som, khong la chan ly)
                                |
                                v
      +-----------------------------------+
      | DB transaction                    |
      | INSERT Orders (unique User+Key)   |
      | UPDATE Stock SET qty=qty-n        |
      |   WHERE id=@id AND qty>=n         |
      | RowsAffected=0 -> rollback        |
      +-----------------------------------+
 Hot row: moi UPDATE xep hang theo khoa hang""",
		"code": r"""// EF Core 8 - atomic UPDATE + idempotency
public async Task<PlaceResult> PlaceAsync(PlaceOrder cmd, CancellationToken ct)
{
	await using var tx = await db.Database.BeginTransactionAsync(ct);

	db.Orders.Add(new Order(cmd.OrderId, cmd.UserId, cmd.IdempotencyKey, cmd.Sku, cmd.Qty));
	try { await db.SaveChangesAsync(ct); }
	catch (DbUpdateException) // vi pham unique (UserId, IdempotencyKey)
	{
		return PlaceResult.Duplicate;   // dispose tx = rollback
	}

	var rows = await db.Products
		.Where(p => p.Sku == cmd.Sku && p.Stock >= cmd.Qty)
		.ExecuteUpdateAsync(s => s.SetProperty(p => p.Stock, p => p.Stock - cmd.Qty), ct);

	if (rows == 0)
	{
		await tx.RollbackAsync(ct);
		return PlaceResult.SoldOut;
	}

	await tx.CommitAsync(ct);
	return PlaceResult.Ok;
}

// Model: chan trung o tang du lieu
// modelBuilder.Entity<Order>()
//   .HasIndex(o => new { o.UserId, o.IdempotencyKey }).IsUnique();

// Redis Lua gate (y tuong): if tonumber(redis.call('GET',KEYS[1])) >= tonumber(ARGV[1])
//   then return redis.call('DECRBY',KEYS[1],ARGV[1]) else return -1 end
""",
		"qa_q": "Interviewer: Atomic UPDATE giải quyết oversell rồi. Nếu một SKU nhận hàng chục nghìn request mỗi giây thì sao, DB vẫn là nút cổ chai?",
		"qa_a": "Đúng, mọi UPDATE xếp hàng theo khoá hàng nên thông lượng của hàng đó có trần. Tôi giảm áp lực theo tầng: cổng Redis loại ngay request vượt tồn kho nên chỉ số lượng gần bằng tồn kho chạm DB; admission control (rate limiter, hàng đợi) làm phẳng đỉnh; nếu vẫn nóng thì chia tồn kho thành N bucket (mỗi bucket một hàng, chọn bucket ngẫu nhiên, hết bucket này thử bucket khác) để song song hoá khoá. Đổi lại phức tạp hơn khi đối soát và có thể báo hết hàng sớm dù còn lẻ ở bucket khác, nên cần bước gom lẻ. DB vẫn là nguồn sự thật.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_net_retry_storm_resilience",
		"topic": "Resilience & Observability",
		"level": "adv",
		"title": "Case Study: Retry storm làm sập service, thiết kế resilience đúng cách",
		"sections": [
			_s("1. Triệu chứng", """
				Service Inventory chậm lại vài phút do DB failover. Thay vì phục hồi sau đó, lưu lượng vào Inventory tăng gấp nhiều lần, chậm kéo dài hàng chục phút, kéo theo Order, Gateway và Frontend cũng timeout hàng loạt. Khi dependency đã khoẻ lại hệ thống vẫn không tự lành: đây là retry storm kèm metastable failure.
			"""),
			_s("2. Chẩn đoán", """
				Dùng OpenTelemetry trace và metric của HttpClient (`http.client.request.duration`, hoặc số request mỗi giây theo downstream). Thấy một request người dùng sinh ra nhiều span lặp lại cùng đích. Đếm các tầng retry: Polly trong HttpClient (3 lần), retry của thư viện SDK (3 lần), retry của gateway/service mesh (2 lần), retry phía client. Nhân lên cho ra hệ số khuếch đại (ví dụ minh hoạ 3 x 3 x 2 = 18).
				Xem log timeout: timeout của lớp ngoài nhỏ hơn tổng của lớp trong, nên lớp ngoài bỏ cuộc trong khi lớp trong vẫn đang gửi lại, tạo việc mồ côi. Xem connection pool và thread pool của downstream: cạn hết kết nối.
			"""),
			_s("3. Nguyên nhân gốc", """
				Retry xếp chồng nhân lên theo từng tầng; retry ngay lập tức, không jitter đồng bộ hoá các client thành các đợt sóng; không có circuit breaker nên tiếp tục đập vào service đang yếu; timeout không theo ngân sách (budget) nên việc cũ vẫn chạy khi không còn ai chờ; không có chặn tải phía server nên hàng đợi tăng, độ trễ tăng, tạo thêm timeout, thêm retry.
			"""),
			_s("4. Phương án", """
				A) Chỉ tăng timeout và số retry. Tưởng là tăng khả năng chịu lỗi nhưng thực ra làm nặng hơn: phình hàng đợi, khuếch đại tải.
				B) Retry có kỷ luật: một tầng sở hữu retry, backoff mũ có jitter, giới hạn số lần, chỉ retry thao tác idempotent và lỗi thoáng qua (5xx/timeout, không phải 4xx), tôn trọng `Retry-After`. Kèm circuit breaker để ngừng đập vào dependency đang lỗi.
				C) Giảm tải từ gốc: timeout theo ngân sách (tổng deadline giảm dần theo chiều sâu cuộc gọi), rate limiter/concurrency limiter phía server để load shedding (503/429 nhanh), bulkhead cô lập pool, và hedging chỉ cho đọc idempotent để cắt đuôi p99.
			"""),
			_s("5. Cách làm được chọn", """
				Chọn B + C. Dùng `Microsoft.Extensions.Http.Resilience` (.NET 8+) cho HttpClient: pipeline gồm total timeout, retry (exponential, `UseJitter = true`, vài lần), circuit breaker, timeout cho từng lần thử. Thứ tự quan trọng: total timeout bao ngoài toàn bộ; timeout từng lần nhỏ hơn total chia cho số lần thử.
				Chọn một nơi duy nhất thực hiện retry cho mỗi cung đường (tắt retry ở mesh/SDK nếu đã có ở app, hoặc ngược lại). Server bật `AddRateLimiter` loại concurrency để từ chối sớm. Hedging chỉ bật cho GET idempotent, giữ số lần hedge thấp vì nó cũng nhân tải. Với tác vụ ghi dùng idempotency key để retry an toàn.
			"""),
			_s("6. Rollout, rollback, đo lại", """
				Thử bằng chaos: làm dependency chậm/lỗi 30-60 giây rồi nhả ra, quan sát hệ số khuếch đại (số request tới dependency chia số request vào) và thời gian tự phục hồi. Chỉ số: tỉ lệ retry, số lần circuit breaker mở, p99, số request bị shed. Triển khai canary trên một client, bật theo từng downstream.
				Rollback: cấu hình pipeline qua options để chỉnh nóng; giữ cấu hình cũ trong feature flag.
			"""),
			_s("7. Bài học và bẫy phỏng vấn", """
				Bẫy: "retry 3 lần là chuẩn". Chuẩn khi một tầng; nhiều tầng thì nhân lũy thừa. Bẫy: retry thao tác không idempotent (POST thanh toán) mà thiếu khoá idempotency. Bẫy: circuit breaker không có phục hồi nửa mở hợp lý (flapping).
				Staff trả lời bằng bốn khái niệm: giảm khuếch đại, jitter, ngân sách timeout, load shedding; kèm cách đo để chứng minh hiệu quả thay vì chỉnh theo cảm tính.
			"""),
		],
		"diagram": """\
Gateway --retry x2--> Order --retry x3--> Inventory(yeu)
                          \\                  ^
                           \\--SDK retry x3---+
 1 request goc -> 2 x 3 x 3 = 18 lan toi Inventory
 (vi du minh hoa)

Dung:  [Total timeout 5s]
          [Retry x2 + jitter]
            [Circuit breaker]
              [Attempt timeout 1.5s] --> Inventory
 + server: concurrency limiter -> 503 som (shed)""",
		"code": r"""// .NET 8 - Microsoft.Extensions.Http.Resilience (Polly v8)
builder.Services.AddHttpClient<InventoryClient>(c => c.BaseAddress = new("https://inventory"))
	.AddResilienceHandler("inventory", pipeline =>
	{
		pipeline.AddTimeout(TimeSpan.FromSeconds(5));     // tong ngan sach (ngoai cung)

		pipeline.AddRetry(new HttpRetryStrategyOptions
		{
			MaxRetryAttempts = 2,
			Delay = TimeSpan.FromMilliseconds(200),
			BackoffType = DelayBackoffType.Exponential,
			UseJitter = true,                             // pha vo dong bo
		});

		pipeline.AddCircuitBreaker(new HttpCircuitBreakerStrategyOptions
		{
			SamplingDuration = TimeSpan.FromSeconds(10),
			FailureRatio = 0.5,
			MinimumThroughput = 20,
			BreakDuration = TimeSpan.FromSeconds(15),
		});

		pipeline.AddTimeout(TimeSpan.FromMilliseconds(1500)); // moi lan thu (trong cung)
	});

// Server: tu choi som thay vi xep hang (.NET 7+)
builder.Services.AddRateLimiter(o =>
{
	o.RejectionStatusCode = StatusCodes.Status503ServiceUnavailable;
	o.AddConcurrencyLimiter("inv", c => { c.PermitLimit = 100; c.QueueLimit = 0; });
});
// app.UseRateLimiter(); app.MapGet(...).RequireRateLimiting("inv");
""",
		"qa_q": "Interviewer: Bạn thêm hedging để giảm p99. Điều gì có thể sai, và khi nào bạn từ chối bật nó?",
		"qa_a": "Hedging gửi thêm một request song song sau một độ trễ nên nhân tải lên; khi downstream đang quá tải nó làm tệ hơn, đúng cơ chế của retry storm. Chỉ an toàn với đọc idempotent, có giới hạn số lần hedge thấp, độ trễ hedge bám vào percentile (ví dụ p95) chứ không cố định tuỳ ý, và nên đi cùng circuit breaker cùng giới hạn đồng thời để tự tắt khi dependency yếu. Tôi từ chối bật cho ghi không idempotent, cho dependency đã gần trần công suất, hoặc khi chưa đo được p99 đến từ tail latency thật chứ không phải từ hàng đợi bên mình.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_net_k8s_graceful_shutdown_rolling",
		"topic": "ASP.NET Core Pipeline & Config",
		"level": "adv",
		"title": "Case Study: Rolling deploy trên Kubernetes làm rớt request, graceful shutdown",
		"sections": [
			_s("1. Triệu chứng", """
				Mỗi lần rolling deploy, dashboard hiện đợt lỗi 502/503 và connection reset trong vài giây, dù có 6 replica và `maxUnavailable = 0`. Một số request dài (export, upload) bị cắt giữa chừng, và message đang xử lý ở worker bị bỏ dở rồi giao lại. Lỗi chỉ xuất hiện lúc deploy hoặc khi autoscaler thu nhỏ.
			"""),
			_s("2. Chẩn đoán", """
				Ghép dòng thời gian từ log (Kestrel, ingress, kubelet): Pod nhận SIGTERM lúc T0; app log `Application is shutting down...` ngay sau T0; nhưng ingress/Service vẫn còn gửi request mới thêm một khoảng sau T0 (do endpoint removal lan truyền không tức thời). Request tới trong khoảng này gặp server đã ngừng nhận: 502/connection refused.
				Kiểm tra: `kubectl describe pod` (Events, lý do kill), `terminationGracePeriodSeconds` (mặc định 30 giây), có `preStop` hay không, readiness probe cấu hình ra sao, và liệu process có thoát bằng mã 137 (SIGKILL) vì hết hạn. So `HostOptions.ShutdownTimeout` (mặc định 30 giây trong .NET 6+) với thời gian request dài nhất.
			"""),
			_s("3. Nguyên nhân gốc", """
				Hai việc chạy song song, không có thứ tự: (1) kubelet gửi SIGTERM; (2) control plane gỡ pod khỏi endpoints/ingress. Việc (2) lan chậm hơn (kube-proxy, ingress controller, DNS cache client). App thoát nhanh nên có cửa sổ ngắn mà traffic vẫn được định tuyến vào pod đã dừng nhận kết nối.
				Thêm các lỗi phụ: readiness vẫn báo healthy trong lúc shutdown; BackgroundService không tôn trọng `stoppingToken` nên bị SIGKILL khi hết hạn; `terminationGracePeriodSeconds` nhỏ hơn thời gian drain cần có; keep-alive connection cũ vẫn gắn vào pod đang tắt.
			"""),
			_s("4. Phương án", """
				A) Tăng số replica và retry ở client để che lỗi. Tốn tài nguyên, không an toàn cho request không idempotent.
				B) `preStop` sleep vài giây (ví dụ `sleep 10`) trước khi SIGTERM tới app, cho endpoint removal kịp lan. Đơn giản, hiệu quả, nhưng là con số kinh nghiệm cần đo; cần image có shell, hoặc dùng hành động sleep gốc của preStop nếu cụm Kubernetes hỗ trợ (kiểm tra phiên bản cụm).
				C) Chủ động trong app: khi `ApplicationStopping` kích hoạt thì readiness báo Unhealthy (để dừng nhận mới), Kestrel drain request đang chạy trong `ShutdownTimeout`, BackgroundService dừng nhận việc mới và hoàn tất việc dở theo `stoppingToken`. Kết hợp B + C là chuẩn.
			"""),
			_s("5. Cách làm được chọn", """
				B + C, với quan hệ thời gian rõ ràng: `terminationGracePeriodSeconds` > preStop + `ShutdownTimeout` + biên an toàn. Ví dụ minh hoạ: preStop 10s, ShutdownTimeout 30s, grace 60s.
				Trong app: đặt `HostOptions.ShutdownTimeout` đủ cho request dài nhất bình thường; readiness check trả Unhealthy sau khi `ApplicationStopping`; liveness chỉ kiểm tra process còn sống, không phụ thuộc DB (tránh restart dây chuyền); thêm startup probe cho app khởi động chậm. Request dài phải nhận `HttpContext.RequestAborted` để dừng sớm khi client huỷ; worker nhận message dùng `stoppingToken`, hoàn tất bản ghi hiện tại, ack rồi dừng. Message đang dở được broker giao lại, nên consumer phải idempotent.
			"""),
			_s("6. Rollout, rollback, đo lại", """
				Kiểm bằng load test liên tục (k6) trong lúc rolling restart, đếm lỗi 5xx: mục tiêu là 0 cho request ngắn. Test riêng: gửi request dài rồi xoá pod, kỳ vọng hoàn tất hoặc bị cắt đúng theo ShutdownTimeout. Theo dõi tỉ lệ 502/503 tại ingress theo từng lần deploy, số pod thoát bằng mã 137.
				Rollback: chỉ là chỉnh manifest (preStop, grace period) và cờ health; áp dụng cho một deployment trước.
			"""),
			_s("7. Bài học và bẫy phỏng vấn", """
				Bẫy: tin rằng `maxUnavailable: 0` đã đủ. Nó đảm bảo pod mới sẵn sàng trước khi tắt pod cũ, không đảm bảo traffic đã ngừng tới pod cũ. Bẫy: liveness probe gọi DB làm cả đàn bị restart khi DB chậm. Bẫy: shell form của `CMD` làm app không nhận SIGTERM (PID 1 là shell); dùng exec form.
				Staff nêu được thứ tự sự kiện, quan hệ giữa các timeout, và cách kiểm chứng bằng thử nghiệm thay vì tin cấu hình.
			"""),
		],
		"diagram": """\
 T0: kubelet --SIGTERM--> Pod
     control plane: go endpoints (lan cham)
 Khong co preStop:
   |--T0--|app dung nhan|---traffic van toi---> 502
 Co preStop + readiness fail:
   [preStop sleep][ApplicationStopping: Unready]
   [Kestrel drain trong ShutdownTimeout][SIGKILL]
   |<---------- terminationGracePeriodSeconds ---------->|""",
		"code": r"""// .NET 8
builder.Services.Configure<HostOptions>(o => o.ShutdownTimeout = TimeSpan.FromSeconds(30));

builder.Services.AddSingleton<ShutdownState>();
builder.Services.AddHealthChecks()
	.AddCheck<ReadyCheck>("ready", tags: new[] { "ready" });

var app = builder.Build();

var life = app.Services.GetRequiredService<IHostApplicationLifetime>();
var state = app.Services.GetRequiredService<ShutdownState>();
life.ApplicationStopping.Register(() => state.Stopping = true);

app.MapHealthChecks("/healthz/ready", new HealthCheckOptions
{
	Predicate = h => h.Tags.Contains("ready")
});
app.MapHealthChecks("/healthz/live", new HealthCheckOptions { Predicate = _ => false });
app.Run();

public sealed class ShutdownState { public volatile bool Stopping; }

public sealed class ReadyCheck(ShutdownState s) : IHealthCheck
{
	public Task<HealthCheckResult> CheckHealthAsync(HealthCheckContext c, CancellationToken ct = default) =>
		Task.FromResult(s.Stopping ? HealthCheckResult.Unhealthy("stopping") : HealthCheckResult.Healthy());
}

public sealed class Worker(IMessageSource src) : BackgroundService
{
	protected override async Task ExecuteAsync(CancellationToken stoppingToken)
	{
		while (!stoppingToken.IsCancellationRequested)
		{
			var msg = await src.ReceiveAsync(stoppingToken);
			await HandleAsync(msg, CancellationToken.None); // hoan tat ban ghi dang xu ly
			await src.AckAsync(msg);
		}
	}
}

// Manifest (y tuong):
// terminationGracePeriodSeconds: 60
// lifecycle.preStop: sleep 10   -> grace > preStop + ShutdownTimeout
""",
		"qa_q": "Interviewer: Pod đã báo Unready và preStop xong, nhưng vẫn thấy vài request mất kết nối ở client. Bạn nghĩ tới đâu tiếp theo?",
		"qa_a": "Nghi ngờ các kết nối keep-alive đang tồn tại: client hoặc ingress giữ kết nối tới pod cũ và vẫn gửi request qua đó dù endpoint đã bị gỡ. Tôi kiểm tra cách ingress/LB drain (connection draining, thời gian giữ kết nối), giảm keep-alive timeout, và quan sát thực tế hành vi đóng kết nối của Kestrel khi dừng (HTTP/2 dùng GOAWAY; hành vi cụ thể cần test trên phiên bản đang dùng). Kiểm tra thêm idle timeout của LB nhỏ hơn của Kestrel để không gửi vào kết nối đã bị đóng. Cuối cùng client phải retry an toàn cho thao tác idempotent. Mọi giả thuyết phải kiểm bằng load test trong lúc rolling restart.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_net_cache_stampede_hybridcache",
		"topic": "Resilience & Observability",
		"level": "adv",
		"title": "Case Study: Cache stampede lúc key hết hạn, HybridCache và single-flight",
		"sections": [
			_s("1. Triệu chứng", """
				Một endpoint trang chủ cache kết quả truy vấn nặng trong 5 phút bằng `IMemoryCache`. Mỗi 5 phút, đúng lúc key hết hạn, DB tăng đột biến (nhiều bản sao cùng truy vấn nặng chạy đồng thời), p99 vọt lên vài giây rồi về bình thường. Triển khai nhiều pod làm số truy vấn trùng tăng theo số pod. Có lần DB quá tải kéo sập cả hệ thống.
			"""),
			_s("2. Chẩn đoán", """
				Tương quan thời điểm: đồ thị DB QPS và độ trễ có chu kỳ bằng TTL. Log EF/OpenTelemetry cho thấy cùng một câu truy vấn (cùng tham số) chạy N lần trong vài mili giây. Metric cache hit/miss: miss tăng thành chùm đúng lúc hết hạn.
				Đọc code: `cache.GetOrCreateAsync(key, factory)` của `IMemoryCache`: tài liệu nêu rõ nó không nguyên tử, nhiều request miss cùng lúc đều chạy factory và giá trị ghi sau cùng thắng. Đó là nguyên nhân.
			"""),
			_s("3. Nguyên nhân gốc", """
				Cache-aside không có single-flight: khi key hết hạn, mọi request đang tới đều thấy miss và cùng tải lại từ nguồn. Mức khuếch đại = số request đồng thời x số pod. TTL cố định cho nhiều key làm chúng hết hạn cùng lúc (thundering herd theo thời điểm). Với L2 phân tán thì mỗi pod lại tự tải, vì khoá trong process không phối hợp liên pod.
			"""),
			_s("4. Phương án", """
				A) Khoá theo key trong process: `ConcurrentDictionary<string, Lazy<Task<T>>>` hoặc `SemaphoreSlim` theo key (single-flight). Tự làm đúng không dễ: dọn dẹp, lỗi factory, huỷ token của một caller làm hỏng cả nhóm.
				B) `HybridCache` (.NET 9, gói Microsoft.Extensions.Caching.Hybrid): `GetOrCreateAsync` gộp các caller đồng thời cùng key trong một instance, chỉ một người chạy factory; hỗ trợ L1 bộ nhớ và L2 (`IDistributedCache`) và tag để xoá nhóm. Không phối hợp giữa các instance/pod nên mỗi pod vẫn có thể gọi factory một lần.
				C) Làm mới sớm/stale-while-revalidate: phục vụ giá trị cũ trong khi một tác vụ nền làm mới trước khi hết hạn, cộng jitter vào TTL. Bảo vệ DB tốt nhất, nhưng phức tạp hơn và có độ cũ dữ liệu. Với yêu cầu liên pod thật sự cần khoá phân tán hoặc nguồn làm mới duy nhất (một job).
			"""),
			_s("5. Cách làm được chọn", """
				Dùng B làm nền (nhanh, ít code, có stampede protection), thêm jitter TTL (ví dụ cộng ngẫu nhiên vài phần trăm) và, cho dữ liệu cực nóng, C: job nền làm mới key định kỳ trước khi hết hạn. Giảm khuếch đại liên pod bằng cách đặt L2 (Redis) để pod thứ hai nhặt kết quả pod thứ nhất vừa ghi; chấp nhận rằng vài pod có thể cùng chạy factory trong khoảnh khắc đầu.
				Chú ý: token huỷ truyền vào factory của HybridCache bị huỷ khi mọi caller đang chờ đều huỷ; không dùng token của riêng request đầu tiên để làm việc dài. Giá trị phải serialize được (mặc định System.Text.Json) vì có thể đi qua L2.
			"""),
			_s("6. Rollout, rollback, đo lại", """
				Thử với load test: nhiều client cùng gọi khi key vừa hết hạn, đếm số lần factory chạy (kỳ vọng 1 mỗi pod). Chỉ số: DB QPS quanh thời điểm hết hạn, hit ratio, thời gian factory, số lần miss đồng thời. Bật dần theo endpoint; rollback về IMemoryCache bằng cờ vì giao diện nhỏ.
				Thêm cảnh báo khi factory chạy lâu hơn ngưỡng để không giữ hàng chờ.
			"""),
			_s("7. Bài học và bẫy phỏng vấn", """
				Bẫy: tưởng `IMemoryCache.GetOrCreateAsync` đã chống stampede. Không. Bẫy: dùng khoá phân tán Redis cho mọi cache miss, gây phụ thuộc và độ trễ mới. Bẫy: cache lỗi (cache cả null/exception) làm lỗi dai dẳng.
				Staff phân biệt rõ: single-flight trong process, phối hợp liên pod, và chiến lược làm mới trước hạn; nêu được trade-off giữa độ tươi dữ liệu và bảo vệ nguồn.
			"""),
		],
		"diagram": """\
 Het han luc T:
 Khong single-flight:
  req1 --miss--> DB query
  req2 --miss--> DB query     <- N x pod truy van trung
  req3 --miss--> DB query
 Co HybridCache (moi pod):
  req1 --miss--> factory --> DB
  req2 --cho--+            (cung key, cung instance)
  req3 --cho--+--> nhan ket qua cua req1
 L1 (RAM) -> L2 (Redis) -> nguon""",
		"code": r"""// .NET 9 - Microsoft.Extensions.Caching.Hybrid
builder.Services.AddHybridCache(o =>
{
	o.DefaultEntryOptions = new HybridCacheEntryOptions
	{
		Expiration = TimeSpan.FromMinutes(5),           // L2
		LocalCacheExpiration = TimeSpan.FromMinutes(2), // L1
	};
});
builder.Services.AddStackExchangeRedisCache(o => o.Configuration = "redis:6379"); // L2 (tuy chon)

public sealed class HomeService(HybridCache cache, AppDb db)
{
	public ValueTask<HomeDto> GetAsync(CancellationToken ct) =>
		cache.GetOrCreateAsync(
			"home:v1",
			async token =>
			{
				var items = await db.Products.AsNoTracking()
					.OrderByDescending(p => p.Sales)
					.Take(20)
					.Select(p => new HomeItem(p.Id, p.Name))
					.ToListAsync(token);
				return new HomeDto(items);
			},
			tags: new[] { "home" },
			cancellationToken: ct);

	public ValueTask InvalidateAsync(CancellationToken ct) =>
		cache.RemoveByTagAsync("home", ct);
}

// Truoc .NET 9 (tu lam single-flight, ngan gon):
// ConcurrentDictionary<string, Lazy<Task<T>>> inflight;
// var t = inflight.GetOrAdd(key, _ => new Lazy<Task<T>>(() => LoadAsync(key))).Value;
// try { return await t; } finally { inflight.TryRemove(key, out _); }
""",
		"qa_q": "Interviewer: HybridCache chống stampede trong một process. Với 20 pod cùng miss một key thì sao, và bạn có chấp nhận không?",
		"qa_a": "Cơ chế gộp chỉ trong cùng instance nên tối đa 20 lần gọi factory đồng thời, không phải hàng nghìn. Với truy vấn có thể chịu 20 bản chạy thì chấp nhận, kèm L2 để pod đến sau nhặt kết quả đã ghi và jitter TTL để các pod không hết hạn cùng giây. Nếu truy vấn quá nặng, tôi chuyển sang làm mới chủ động: một job duy nhất (lease/leader hoặc khoá phân tán có TTL) làm mới trước hạn, request chỉ đọc; chấp nhận dữ liệu cũ vài giây. Tôi nói rõ khoá phân tán không phải chân lý (TTL, GC pause) nên chỉ dùng cho tối ưu, không cho tính đúng.",
	},
	# ------------------------------------------------------------------
	{
		"id": "cs_net_captive_dependency_dbcontext",
		"topic": "DI, Lifetimes & Design",
		"level": "mid",
		"title": "Case Study: Captive dependency, DbContext trong Singleton và lỗi ngẫu nhiên",
		"sections": [
			_s("1. Triệu chứng", """
				Sau một lần refactor, production xuất hiện lỗi ngẫu nhiên, không tái hiện được ở máy dev: `InvalidOperationException: A second operation was started on this context instance before a previous operation completed`, thỉnh thoảng `ObjectDisposedException` hoặc dữ liệu cũ (một người sửa nhưng người khác không thấy thay đổi). Bộ nhớ tăng chậm theo thời gian. Tải thấp thì ít lỗi, tải cao thì lỗi nhiều.
			"""),
			_s("2. Chẩn đoán", """
				Đọc stack trace: các lỗi xuất hiện từ cùng một service. Kiểm tra cách đăng ký DI: `AddSingleton<PriceService>()` trong khi PriceService nhận `AppDb` (scoped) qua constructor. Ngoài môi trường Development, kiểm tra scope không được bật mặc định nên mọi thứ vẫn chạy mà không báo lỗi.
				Bật kiểm tra: `builder.Host.UseDefaultServiceProvider(o => { o.ValidateScopes = true; o.ValidateOnBuild = true; })`. Chạy lại, thấy lỗi `Cannot consume scoped service 'AppDb' from singleton 'PriceService'`. Với bộ nhớ: gcdump cho thấy một DbContext sống rất lâu với ChangeTracker chứa hàng nghìn entity.
			"""),
			_s("3. Nguyên nhân gốc", """
				Captive dependency: singleton giữ chặt một scoped (hoặc transient) instance nên instance đó có vòng đời của singleton. DbContext không thread-safe và không dành cho dùng lâu: nhiều request dùng chung một instance gây lỗi "second operation"; ChangeTracker tích luỹ entity (tốn bộ nhớ và trả dữ liệu cũ từ identity map); instance có thể bị dispose khi scope gốc kết thúc.
				Ở Development, ValidateScopes mặc định bật nên lỗi thường lộ sớm; ở đây nó lọt vì container staging/production chạy với môi trường khác và test tải đồng thời cao chỉ có trên production.
			"""),
			_s("4. Phương án", """
				A) Đổi PriceService thành Scoped. Đơn giản nhất nếu không cần trạng thái dùng chung; nhưng mất lợi thế singleton (cache trong bộ nhớ, khởi tạo đắt).
				B) Giữ Singleton, tạo scope khi cần: inject `IServiceScopeFactory`, mỗi thao tác `using var scope = factory.CreateScope(); var db = scope.ServiceProvider.GetRequiredService<AppDb>();`. Phù hợp BackgroundService/hosted service.
				C) `AddDbContextFactory<AppDb>()` và inject `IDbContextFactory<AppDb>`: mỗi thao tác `await using var db = await factory.CreateDbContextAsync(ct)`. Rõ vòng đời, hợp với singleton/Blazor Server. Lưu ý với `AddDbContextPool` trạng thái được reset khi trả về pool, không dùng nó để lưu state.
			"""),
			_s("5. Cách làm được chọn", """
				Hầu hết service nghiệp vụ nên Scoped (A). Các thành phần phải singleton (cache, hosted service) dùng C (factory) vì rõ ràng và ít boilerplate hơn B. Giữ dữ liệu tĩnh ở singleton dưới dạng DTO không liên quan tracker, tải qua `AsNoTracking`.
				Bật `ValidateScopes` và `ValidateOnBuild` cả ở môi trường staging/CI qua một test khởi động (build provider và resolve các service chính) để bắt lỗi trước khi lên production. Với trường hợp một singleton cần chọn dịch vụ theo ngữ cảnh, dùng keyed services (.NET 8) hoặc factory thay vì dựng thủ công.
			"""),
			_s("6. Rollout, rollback, đo lại", """
				Chạy test tải đồng thời cao trên staging với ValidateScopes bật, kỳ vọng không còn lỗi "second operation". Theo dõi số lỗi, mức bộ nhớ ổn định (Gen2 đi ngang), thời gian truy vấn không đổi đáng kể do tạo DbContext (rẻ vì model được cache và provider có pooling kết nối).
				Rollback là revert đăng ký DI; thay đổi nhỏ nên rủi ro thấp. Thêm analyzer/test kiến trúc cấm singleton phụ thuộc DbContext.
			"""),
			_s("7. Bài học và bẫy phỏng vấn", """
				Bẫy: "bọc DbContext trong lock để dùng chung". Cách này tuần tự hoá toàn bộ truy cập và vẫn còn vấn đề tracker. Bẫy: chỉ tin ValidateScopes ở dev. Bẫy: inject `IServiceProvider` rồi gọi `GetService` ở khắp nơi (service locator) thay vì thiết kế vòng đời đúng.
				Staff nêu được quy tắc: dịch vụ chỉ phụ thuộc vào dịch vụ có vòng đời bằng hoặc dài hơn, và công cụ kiểm chứng tự động.
			"""),
		],
		"diagram": """\
 Singleton (song suot process)
   +-- AppDb  <-- bi giu (captive), dung chung moi request
          ^   ^   ^
          |   |   |  3 request dong thoi
         R1  R2  R3  -> "second operation..." / du lieu cu

 Dung:
 Singleton --> IDbContextFactory<AppDb>
                  |  moi thao tac:
                  v
              CreateDbContextAsync() -> dung -> Dispose""",
		"code": r"""// .NET 8
builder.Host.UseDefaultServiceProvider(o =>
{
	o.ValidateScopes = true;   // bat singleton -> scoped
	o.ValidateOnBuild = true;  // bat thieu dang ky luc khoi dong
});

builder.Services.AddDbContextFactory<AppDb>(o => o.UseNpgsql(cs));
builder.Services.AddSingleton<PriceCache>();

public sealed class PriceCache(IDbContextFactory<AppDb> factory)
{
	private readonly SemaphoreSlim _gate = new(1, 1);
	private Dictionary<long, decimal>? _prices;

	public async Task<decimal?> GetAsync(long id, CancellationToken ct)
	{
		if (_prices is null)
		{
			await _gate.WaitAsync(ct);
			try
			{
				if (_prices is null)
				{
					await using var db = await factory.CreateDbContextAsync(ct);
					_prices = await db.Products.AsNoTracking()
						.ToDictionaryAsync(p => p.Id, p => p.Price, ct);
				}
			}
			finally { _gate.Release(); }
		}
		return _prices.TryGetValue(id, out var v) ? v : null;
	}
}

// Hosted service dung scope:
// using var scope = scopeFactory.CreateScope();
// var db = scope.ServiceProvider.GetRequiredService<AppDb>();
""",
		"qa_q": "Interviewer: ValidateScopes chặn Singleton dùng Scoped trực tiếp. Còn lỗi captive nào mà nó không bắt được?",
		"qa_a": "Nhiều. ValidateScopes chỉ kiểm đồ thị phụ thuộc đã đăng ký, không thấy trạng thái bị giữ gián tiếp: một singleton lưu entity đã nạp từ DbContext (tham chiếu ngược tới tracker), lưu HttpContext hoặc ClaimsPrincipal của request, giữ transient IDisposable mãi mãi, hoặc tự resolve bằng IServiceProvider gốc rồi cache kết quả. Với các ca này tôi dựa vào code review, test tải đồng thời, và gcdump/gcroot để thấy đối tượng sống quá lâu.",
	},
]
