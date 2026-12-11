"""Curriculum & interview bank for pocket-dotnet (Basic -> Mid -> Advanced)."""

SPEC = {
	"app_id": "pocket-dotnet",
	"title": ".NET & C# Mastery",
	"tagline": "Cơ bản -> Memory/Async/DI/EF -> High-Perf & Phỏng vấn thực chiến",
	"lessons": [
		{
			"id": "dn_pipeline",
			"level": "basic",
			"title": "Middleware, Request Pipeline & Short-Circuiting",
			"steps": [
				{
					"tag": "Bản chất",
					"heading": "Mô hình Ống lồng nhau (Russian Doll / Onion Pipeline)",
					"body": "Mỗi HTTP Request đi qua chuỗi Middleware theo thứ tự đăng ký trong Program.cs (Request đi vào -> xử lý -> gọi await next() -> đi tiếp -> Response quay ngược trở ra). Dùng Use() để nối tiếp, Run() cho terminal middleware (dừng pipeline), Map() để rẽ nhánh.",
					"diagram": (
						"Request ──▶ [ExceptionHandler]\n"
						"              ├──▶ [Routing / CORS]\n"
						"              │      ├──▶ [Auth -> Authz]\n"
						"              │      │      └──▶ [Endpoint]\n"
						"Response ◀────┴──────┴──────────────────┘"
					),
					"code": "app.UseExceptionHandler();\napp.UseHttpsRedirection();\napp.UseRouting();\napp.UseCors();\napp.UseAuthentication();\napp.UseAuthorization();\napp.UseRateLimiter();\napp.MapControllers();",
					"fact": "Thứ tự sai 1 dòng là chết: đặt UseAuthorization() trước UseAuthentication() -> mọi request 401/403 dù token hợp lệ!",
					"takeaway": "Middleware chạy theo thứ tự FIFO lúc vào và LIFO lúc ra; luôn đặt ExceptionHandler ở đầu và Auth đúng cặp Authentication -> Authorization.",
				},
				{
					"tag": "Thực tế",
					"heading": "Short-circuiting & Custom Middleware (IMiddleware vs Convention)",
					"body": "Short-circuiting là middleware tự trả response (vd: RateLimit 429, Cache hit, Auth 401) mà KHÔNG gọi `await next()`, giúp tiết kiệm CPU phía sau. Custom middleware theo convention được khởi tạo như Singleton (nên không inject Scoped qua constructor, phải truyền vào `InvokeAsync(HttpContext ctx, AppDbContext db)`!).",
					"fact": "Nếu muốn inject Scoped service thẳng vào constructor của Middleware, hãy implement interface `IMiddleware` và đăng ký Scoped vào DI.",
					"takeaway": "Convention middleware có lifetime Singleton -> inject Scoped vào InvokeAsync; hoặc dùng IMiddleware.",
				},
				{
					"tag": "Why-Not",
					"heading": "Hỏi ngược (MSA): Sao Order Service không gọi HTTP thẳng sang Payment, Inventory, Email cùng lúc?",
					"body": (
						"1) Nhân xác suất lỗi & Cascading Failure: Nếu 4 service mỗi cái uptime 99.9%, gọi chuỗi đồng bộ làm xác suất thành công giảm xuống; chỉ cần Email Service treo 5 giây -> toàn bộ thread/connection của Order Service bị giữ 5 giây và chết dây chuyền.\n"
						"2) Coupling & Thất bại nửa chừng: Payment trừ tiền xong nhưng Inventory timeout -> ai hoàn tiền? Bạn buộc phải tự viết logic bù trừ phức tạp trong API đồng bộ.\n"
						"3) Không hấp thụ được Spike tải: Lúc Flash Sale 10.000 đơn/giây, gọi HTTP thẳng đánh sập DB của các service phía sau thay vì để Queue làm bộ đệm (load leveling)."
					),
					"fact": "Ngoại lệ: Bước cần phản hồi tức thì cho UI (vd: check tồn kho/giá ngay lúc bấm Thanh toán) vẫn gọi HTTP/gRPC đồng bộ với Timeout ngắn + Circuit Breaker; còn Email, Loyalty, Invoice, Analytics luôn đẩy qua Queue (Outbox + Inbox).",
					"takeaway": "Tách rõ Synchronous (cần ngay cho UX, có Timeout/Breaker) và Asynchronous (MQ + Outbox/Inbox).",
				},
			],
		},
		{
			"id": "dn_ex",
			"level": "mid",
			"title": "Global Exception Handler (.NET 8 IExceptionHandler) & ProblemDetails",
			"steps": [
				{
					"tag": "Bản chất",
					"heading": "Thay try-catch lặp lại bằng Pipeline Exception Handler",
					"body": "Thay vì bọc try-catch ở mọi Controller, đặt Global Exception Handler ở đầu pipeline để bắt mọi lỗi chưa xử lý, log đầy đủ correlationId/traceId và trả về JSON chuẩn RFC 9457 (ProblemDetails) không lộ stack trace ra ngoài.",
					"code": "builder.Services.AddExceptionHandler<GlobalExceptionHandler>();\nbuilder.Services.AddProblemDetails();\n// Trong GlobalExceptionHandler : IExceptionHandler\npublic async ValueTask<bool> TryHandleAsync(HttpContext ctx, Exception ex, CancellationToken ct)",
					"fact": "Từ .NET 8, có thể chuỗi nhiều `IExceptionHandler` (vd: ValidationExceptionHandler -> NotFoundHandler -> FallbackHandler); handler nào trả `true` sẽ dừng chuỗi.",
					"takeaway": "Dùng IExceptionHandler + AddProblemDetails() để chuẩn hoá lỗi HTTP 400/404/409/500 sạch sẽ và dễ debug bằng traceId.",
				},
			],
		},
		{
			"id": "dn_options",
			"level": "mid",
			"title": "Options Pattern (IOptions vs Snapshot vs Monitor) & Caching",
			"steps": [
				{
					"tag": "Bản chất",
					"heading": "Chọn đúng IOptions / IOptionsSnapshot / IOptionsMonitor",
					"body": "1) IOptions<T>: Singleton, đọc 1 lần lúc start (nhanh nhất, không reload khi appsettings.json đổi). 2) IOptionsSnapshot<T>: Scoped, tự đọc lại mỗi HTTP request. 3) IOptionsMonitor<T>: Singleton nhưng theo dõi thay đổi real-time (`CurrentValue` + `OnChange`) — dùng được trong BackgroundService!",
					"code": "builder.Services.AddOptions<JwtOpts>().BindConfiguration(\"Jwt\").ValidateDataAnnotations().ValidateOnStart();",
					"fact": "Luôn thêm `.ValidateOnStart()` để app báo lỗi NGAY LÚC KHỞI ĐỘNG nếu thiếu config quan trọng, thay vì chạy tới lúc khách gọi mới sập!",
					"takeaway": "ValidateOnStart() bắt thiếu config sớm; IOptionsMonitor dùng trong Singleton/Worker cần reload nóng.",
				},
				{
					"tag": "Nâng cao",
					"heading": "IMemoryCache vs IDistributedCache vs HybridCache (.NET 9)",
					"body": "IMemoryCache lưu trên RAM từng instance (nhanh nhất, nhưng lệch cache giữa nhiều pod). IDistributedCache (Redis) dùng chung nhiều pod nhưng cần serialize. HybridCache kết hợp cả L1 (RAM) + L2 (Redis) và tự chống Cache Stampede (chỉ 1 request chui xuống DB khi cache miss đồng loạt!).",
					"takeaway": "HybridCache giải quyết gọn cả 2 bài toán: tốc độ L1 RAM + đồng bộ L2 Redis + Stampede protection.",
				},
			],
		},
		{
			"id": "dn_mem",
			"level": "basic",
			"title": "CLR, JIT/PGO, Stack vs Heap, Span<T> & GC",
			"steps": [
				{
					"tag": "Bản chất",
					"heading": "Code C# chạy thế nào? IL -> Tiered JIT + Dynamic PGO",
					"body": "C# biên dịch ra IL (Intermediate Language). Lúc chạy, CLR dùng Tiered JIT: lần đầu compile nhanh (Tier 0), hàm nào chạy nóng (hot path) được tối ưu lại bằng Dynamic PGO (Tier 1) dựa trên dữ liệu thực tế. NativeAOT bỏ qua JIT, compile thẳng ra mã máy.",
					"takeaway": ".NET hiện đại đạt hiệu năng rất cao nhờ Tiered JIT + Dynamic PGO (hoặc NativeAOT cho cold-start nhanh).",
				},
				{
					"tag": "Bản chất",
					"heading": "Gen 0/1/2, LOH (>=85KB) & Zero-Allocation với Span<T>",
					"body": "Reference type (class) nằm trên Managed Heap do GC quản lý: Gen 0 (ngắn hạn, thu hồi rất nhanh), Gen 1, Gen 2 (sống lâu), và LOH (object >= 85KB, ít compact nên dễ phân mảnh). Span<T> là ref struct trỏ thẳng vào lát cắt memory (stack/heap) không cấp phát mới!",
					"diagram": (
						"Managed Heap:\n"
						" [Gen 0: mới, nhanh] -> [Gen 1] -> [Gen 2: sống lâu]\n"
						" [LOH >= 85KB: mảng lớn, dễ phân mảnh]\n\n"
						"Span<T> (Stack-only ref struct): 0 Heap alloc!"
					),
					"code": "ReadOnlySpan<char> part = line.AsSpan().Slice(0, 5); // 0 bytes allocated!",
					"takeaway": "Dùng Span<T>/ArrayPool<T> để giảm áp lực GC trên hot path thay vì Substring/new byte[] liên tục.",
				},
			],
		},
		{
			"id": "dn_async",
			"level": "mid",
			"title": "Async/Await State Machine, Task vs ValueTask & Deadlock",
			"steps": [
				{
					"tag": "Bản chất",
					"heading": "Async KHÔNG tự tạo Thread mới — nó trả Thread về Pool khi chờ I/O",
					"body": "Compiler biến hàm async thành State Machine. Khi gặp `await` I/O (DB, HTTP), thread hiện tại được trả về ThreadPool để phục vụ request khác; khi I/O xong qua IOCP/epoll, ThreadPool nhận callback chạy tiếp phần sau await.",
					"takeaway": "Async tăng throughput (khả năng chịu tải I/O), KHÔNG làm 1 phép tính CPU chạy nhanh hơn.",
				},
				{
					"tag": "Bẫy",
					"heading": "ThreadPool Starvation & Sync-over-Async (.Result / .Wait())",
					"body": "Gọi `.Result` hoặc `.Wait()` chặn cứng 1 ThreadPool thread để chờ Task khác (cũng cần ThreadPool thread hoàn thành) -> gây Deadlock (trên context cũ) hoặc ThreadPool Starvation (server CPU thấp nhưng toàn bộ API treo cứng dưới tải!). Dùng `ValueTask<T>` khi hot path thường trả kết quả đồng bộ (như cache hit).",
					"diagram": (
						"[Req] -> Thread #1 -> await DbQueryAsync()\n"
						"              │ (Thread #1 trả về ThreadPool!)\n"
						"         [DB đang xử lý I/O]\n"
						"              │ (IOCP báo xong)\n"
						"         Thread #4 chạy tiếp phần sau await"
					),
					"code": "// Cấm: var x = GetUserAsync().Result;\n// Chuẩn: var x = await GetUserAsync(ct);",
					"takeaway": "Async all the way down; luôn truyền CancellationToken và tuyệt đối tránh .Result/.Wait().",
				},
				{
					"tag": "Why-Not",
					"heading": "Hỏi ngược: Tại sao `async/await` không tạo luôn 1 OS Thread mới cho mỗi request?",
					"body": (
						"1) Tốn RAM khổng lồ: Mỗi OS Thread mặc định cấp ~1MB Stack memory (cộng kernel thread structures). 10.000 kết nối đồng thời = ~10GB RAM chỉ để giữ Stack rỗng!\n"
						"2) OS Context Switching đắt đỏ: CPU phải lưu/nạp thanh ghi, làm hỏng L1/L2 CPU cache mỗi lần chuyển qua lại giữa hàng nghìn thread -> hiệu năng tụt thảm.\n"
						"3) Cơ chế thật của `await`: Khi chờ I/O (DB/Socket), OS dùng IOCP (Windows) hoặc epoll (Linux) để theo dõi hoàn tất ở tầng kernel mà KHÔNG cần thread đứng chờ. Thread được trả về ThreadPool phục vụ request khác."
					),
					"fact": "Ngoại lệ: Tác vụ thuần tính toán CPU nặng (nén ảnh, mã hoá, ML inference) không có I/O chờ -> `async` không giúp nhanh hơn, phải đẩy sang Background Queue / `Parallel.ForEachAsync` giới hạn số core.",
					"takeaway": "Async tối ưu cho I/O-bound scalability (ít thread phục vụ nhiều connection); không làm phép tính CPU chạy nhanh hơn.",
				},
			],
		},
		{
			"id": "dn_di",
			"level": "mid",
			"title": "DI Lifetimes & Bẫy Captive Dependency",
			"steps": [
				{
					"tag": "Bản chất",
					"heading": "Transient vs Scoped vs Singleton",
					"body": "Transient: tạo mới mỗi lần inject. Scoped: 1 instance dùng chung trong suốt 1 HTTP request (chuẩn cho DbContext). Singleton: sống suốt vòng đời app.",
					"takeaway": "DbContext luôn đăng ký Scoped; service nhẹ stateless có thể Transient/Singleton.",
				},
				{
					"tag": "Bẫy",
					"heading": "Captive Dependency — Lỗi chết người khi inject Scoped vào Singleton",
					"body": "Nếu Singleton giữ tham chiếu tới Scoped service (như DbContext), Scoped service đó bị 'bắt làm tù binh' sống mãi theo Singleton -> rò rỉ bộ nhớ, dữ liệu cũ, và lỗi concurrency DbContext! ASP.NET Core bật ValidateScopes=true ở Development để bắt ngay lỗi này.",
					"diagram": (
						"SAI (Captive): [Singleton] ──▶ [Scoped DbContext]\n"
						"               (DbContext sống mãi -> Memory Leak!)\n\n"
						"ĐÚNG: [Singleton] ──▶ [IServiceScopeFactory]\n"
						"                         └─▶ CreateAsyncScope()"
					),
					"code": "// Khi Singleton cần Scoped -> inject IServiceScopeFactory:\nusing var scope = _scopeFactory.CreateScope();",
					"takeaway": "Singleton không bao giờ nhận trực tiếp Scoped; hãy dùng IServiceScopeFactory.",
				},
				{
					"tag": "Why-Not",
					"heading": "Hỏi ngược: Sao không đăng ký mọi service là Transient (hoặc mọi thứ là Singleton)?",
					"body": (
						"1) Vì sao không toàn `Transient`: Mọi lần inject đều `new` instance mới -> tăng áp lực rác Gen 0/1 cho GC; tệ hơn là phá vỡ Unit of Work (Controller và Repository trong cùng 1 request nhận 2 `DbContext` khác nhau nên `SaveChanges` sót dữ liệu!).\n"
						"2) Vì sao không toàn `Singleton`: `DbContext` giữ ChangeTracker và kết nối DB — nó KHÔNG thread-safe. Nếu `Singleton` giữ `DbContext` (Captive Dependency) thì 2 HTTP request chạy song song sẽ đụng độ ném `InvalidOperationException` và rò rỉ RAM vô hạn."
					),
					"fact": "Ngoại lệ: Trong `BackgroundService` (vốn là Singleton), nếu cần dùng EF Core thì inject `IServiceScopeFactory` hoặc `IDbContextFactory<AppDbContext>` để tạo DbContext ngắn hạn cho từng job.",
					"takeaway": "Stateless -> Singleton; Request state (DbContext/UnitOfWork) -> Scoped; Nhẹ ngắn độc lập -> Transient.",
				},
			],
		},
		{
			"id": "dn_ef",
			"level": "mid",
			"title": "EF Core, IQueryable vs IEnumerable & Tối ưu N+1",
			"steps": [
				{
					"tag": "Bản chất",
					"heading": "IQueryable dịch sang SQL; IEnumerable kéo cả bảng lên RAM!",
					"body": (
						"1) `IQueryable<T>` giữ Expression Tree: mọi `.Where()`, `.OrderBy()`, `.Take()` được EF Core biên dịch thành 1 câu SQL `SELECT ... WHERE ... LIMIT` chạy ngay tại DB.\n"
						"2) Nếu bạn gọi `.ToList()` sớm hoặc ép kiểu sang `IEnumerable<T>` trước khi `.Where()`, EF Core tải TOÀN BỘ hàng triệu dòng về RAM app rồi C# mới lọc (Client-side evaluation) -> gây OOM crash!\n"
						"3) Tracking mặc định: EF Core giữ snapshot mọi entity trong ChangeTracker để so sánh lúc `SaveChanges()` -> tốn RAM/CPU nếu chỉ đọc."
					),
					"code": "var users = await db.Users.AsNoTracking()\n  .Where(u => u.IsActive)\n  .Select(u => new UserDto(u.Id, u.Name))\n  .ToListAsync(ct);",
					"takeaway": "Query chỉ đọc dùng AsNoTracking() + Select() projection; tránh Include quá sâu gây Cartesian Explosion (hoặc dùng AsSplitQuery()).",
				},
			],
		},
		{
			"id": "dn_perf",
			"level": "adv",
			"title": "High-Performance: Channel<T>, IHttpClientFactory & Polly",
			"steps": [
				{
					"tag": "Nâng cao",
					"heading": "Socket Exhaustion & Stale DNS với HttpClient",
					"body": "Tạo `new HttpClient()` mỗi request gây cạn kiệt TCP socket (TIME_WAIT). Dùng 1 `static HttpClient` mãi thì không cập nhật DNS khi IP đổi. Giải pháp chuẩn: `IHttpClientFactory` (hoặc `SocketsHttpHandler` với `PooledConnectionLifetime`) vừa tái sử dụng connection vừa xoay DNS định kỳ!",
					"takeaway": "Luôn dùng IHttpClientFactory (Typed/Named Client) kết hợp Polly Retry/Circuit Breaker/Timeout.",
				},
				{
					"tag": "Nâng cao",
					"heading": "Producer/Consumer tốc độ cao với System.Threading.Channels",
					"body": "`Channel<T>` là hàng đợi async lock-free hiện đại thay cho `BlockingCollection`, hỗ trợ `BoundedChannelOptions` (backpressure khi consumer chậm hơn producer) để bảo vệ RAM.",
					"code": "var ch = Channel.CreateBounded<Job>(new BoundedChannelOptions(1000) { FullMode = BoundedChannelFullMode.Wait });",
					"takeaway": "Dùng Bounded Channel<T> cho background worker pipeline trong .NET thay vì BlockingCollection.",
				},
				{
					"tag": "Why-Not",
					"heading": "Hỏi ngược: Sao không `using (new HttpClient())` và không Retry ngay khi downstream lỗi?",
					"body": (
						"1) Socket Exhaustion (`TIME_WAIT`): Khi `Dispose()` `HttpClient`, kết nối TCP đóng lại nhưng OS giữ port ở trạng thái `TIME_WAIT` từ 1–4 phút để tránh gói tin trễ. Gọi vài trăm request/giây sẽ cạn sạch ~65.000 ephemeral ports -> nổ `SocketException`!\n"
						"2) Stale DNS nếu dùng `static HttpClient`: Giữ 1 connection mở mãi thì khi Load Balancer/API đổi IP DNS, app vẫn gửi vào IP cũ -> dùng `IHttpClientFactory` (hoặc `PooledConnectionLifetime = 2m`) tự xoay DNS.\n"
						"3) Retry Storm: Nếu 1.000 client thấy lỗi 503 mà retry NGAY 3 lần liên tiếp -> nhân tải lên 3.000 RPS đánh sập hẳn service đang hấp hối! Phải dùng Exponential Backoff + Jitter + Circuit Breaker."
					),
					"fact": "Ngoại lệ: Tuyệt đối KHÔNG retry các request ghi (POST/PATCH) không có `Idempotency-Key`, nếu không sẽ tạo trùng đơn hàng/trừ tiền 2 lần!",
					"takeaway": "Dùng IHttpClientFactory + Polly (Exponential Backoff + Jitter + Circuit Breaker) + DLQ cho MQ.",
				},
			],
		},
		{
			"id": "dn_senior_diag",
			"level": "adv",
			"title": "[Senior] Profiling (dotnet-counters/dump), OpenTelemetry & Graceful Shutdown",
			"steps": [
				{
					"tag": "Debug Prod",
					"heading": "Bắt Memory Leak & ThreadPool Starvation bằng dotnet-tools",
					"body": "Senior không đoán mò bằng mắt: dùng `dotnet-counters monitor` xem `threadpool-queue-length` (tăng vọt = starvation!), `gen-2-gc-count`, `loh-size`. Khi nghi leak RAM, lấy snapshot bằng `dotnet-gcdump collect` rồi mở soi xem class nào giữ tham chiếu (hay gặp: event handler không `+=/-=`, `CancellationTokenSource.Register` quên `Dispose`, `IMemoryCache` không set SizeLimit).",
					"diagram": (
						"dotnet-counters -> thấy threadpool-queue-length tăng\n"
						"   └─▶ dotnet-trace / dotnet-dump -> tìm .Result/.Wait()\n"
						"dotnet-counters -> thấy Gen2/LOH tăng không giảm\n"
						"   └─▶ dotnet-gcdump -> soi GC Root giữ object!"
					),
					"code": "dotnet-counters monitor -p <PID> --counters System.Runtime\ndotnet-gcdump collect -p <PID>",
					"fact": "Trick: `[LoggerMessage(Level = LogLevel.Information, Message = \"Order {Id}\")]` dùng Source Generator của .NET 6+ tạo log KHÔNG boxing, KHÔNG cấp phát mảng params object[]!",
					"takeaway": "Biết quy trình dotnet-counters -> dotnet-trace/gcdump là điểm cộng cực lớn ở vòng Senior.",
				},
				{
					"tag": "Kiến trúc",
					"heading": "Graceful Shutdown, Rate Limiting & OpenTelemetry",
					"body": "Khi Kubernetes gửi `SIGTERM` để scale down pod, ASP.NET Core kích hoạt `IHostedService.StopAsync(ct)` và chờ hết timeout (mặc định 30s) để hoàn thành các HTTP request đang chạy dở (nên phải truyền `CancellationToken` tới DB/HttpClient!). Dùng `AddRateLimiter` (Sliding Window / Token Bucket) bảo vệ API ngay ở middleware đầu.",
					"code": "builder.Services.AddOpenTelemetry().WithTracing(t => t.AddAspNetCoreInstrumentation().AddHttpClientInstrumentation());",
					"fact": "Nếu pod Kubernetes bị kill giữa chừng (502 Bad Gateway lúc deploy), kiểm tra `HostOptions.ShutdownTimeout` (nâng lên 30–60s) và `preStop` sleep 5s để kube-proxy kịp rút endpoint!",
					"takeaway": "Graceful shutdown + CancellationToken + OpenTelemetry traceId giúp hệ thống zero-downtime khi deploy.",
				},
			],
		},
	],
	"shorts": [
		{"id": "dns1", "title": "Captive Dependency", "core": "Singleton giữ Scoped service làm Scoped sống mãi như Singleton.", "analogy": "Khách thuê phòng theo ngày (Scoped) bị nhốt luôn vào hợp đồng trọn đời của chủ nhà (Singleton).", "one_liner": "Không inject Scoped (như DbContext) vào Singleton; hãy dùng IServiceScopeFactory."},
		{"id": "dns2", "title": "ThreadPool Starvation", "core": ".Result/.Wait() khoá threadPool khiến mọi request khác xếp hàng chờ dù CPU 5%.", "analogy": "10 nhân viên phục vụ đứng khoanh tay chờ 10 món ăn chưa ra, không ai đi nhận đơn mới.", "one_liner": "Luôn await từ đầu tới cuối (async all the way), không dùng .Result/.Wait()."},
		{"id": "dns3", "title": "IQueryable vs IEnumerable", "core": "IQueryable lọc ở DB (SQL); IEnumerable lọc trên RAM sau khi kéo dữ liệu về.", "analogy": "Nhờ kho chọn đúng 5 cuốn sách rồi giao vs chở cả 100.000 cuốn về nhà rồi tự tìm.", "one_liner": "Luôn giữ IQueryable tới sát lúc .ToListAsync(), kết hợp AsNoTracking() khi chỉ đọc."},
		{"id": "dns4", "title": "HttpClient Socket Exhaustion", "core": "new HttpClient() liên tục làm kẹt socket ở trạng thái TIME_WAIT.", "analogy": "Mỗi cuộc gọi lại mua 1 SIM mới rồi vứt đi thay vì giữ thuê bao dùng chung.", "one_liner": "Dùng IHttpClientFactory để pool connection handler và tự refresh DNS."},
		{"id": "dns5", "title": "Span<T> & Zero-Alloc", "core": "ref struct trỏ trực tiếp vào lát cắt bộ nhớ mà không cấp phát trên Heap.", "analogy": "Đặt thước kẻ lên trang sách gốc để đọc đoạn cần thiết thay vì photo ra tờ giấy mới.", "one_liner": "Span<T> loại bỏ cấp phát trung gian trên hot path, giảm gánh nặng cho GC Gen 0/LOH."},
		{"id": "dns6", "title": "Middleware Order", "core": "Middleware chạy FIFO lúc vào, LIFO lúc ra; sai thứ tự sẽ hỏng Auth/CORS/Exception.", "analogy": "Dây chuyền kiểm tra an ninh sân bay: Soi vé (Auth) phải đứng trước Cổng lên máy bay (Authz).", "one_liner": "UseExceptionHandler đầu tiên -> Routing -> CORS -> Authentication -> Authorization -> Endpoints."},
		{"id": "dns7", "title": "IOptionsSnapshot vs Monitor", "core": "Snapshot là Scoped (reload mỗi request); Monitor là Singleton (reload nóng qua OnChange).", "analogy": "Snapshot là tờ báo sáng đọc mỗi lượt; Monitor là bảng điện tử tự nhảy số ngay khi có tin.", "one_liner": "Dùng ValidateOnStart() kèm IOptionsMonitor nếu Singleton cần đọc config cập nhật nóng."},
		{"id": "dns8", "title": "[LoggerMessage] 0-Alloc", "core": "Source-generated logging không boxing value type và không cấp phát mảng params object[].", "analogy": "In sẵn mẫu phiếu điền tên thay vì mỗi lần viết lại cả tờ từ đầu.", "one_liner": "Dùng [LoggerMessage] trên hot path để giảm rác Gen 0 cho GC."},
		{"id": "dns9", "title": "Graceful Shutdown (SIGTERM)", "core": "Truyền CancellationToken từ Request/StopAsync xuống DB & preStop hook để không rớt 502 lúc deploy.", "analogy": "Đóng cửa hàng: ngừng nhận khách mới trước, phục vụ xong khách đang ăn rồi mới tắt đèn.", "one_liner": "Phối hợp Graceful Shutdown + CancellationToken + preStop sleep 5s trên Kubernetes."},
	],
	"twists": [
		{
			"scenario": "Service ASP.NET Core trên production đột nhiên timeout hàng loạt khi traffic tăng, nhưng CPU chỉ 12% và RAM rất dư!",
			"options": [
				"ThreadPool Starvation do đâu đó gọi .Result/.Wait() (sync-over-async) làm cạn thread khả dụng",
				"Garbage Collector đang chạy ở Gen 0 quá nhanh",
				"Dùng Span<T> làm tràn Stack",
				"Đăng ký quá nhiều Middleware logging",
			],
			"answer": 0,
			"why": "Thread bị block đồng bộ khi chờ I/O nên CPU nhàn rỗi hoàn toàn, còn request mới phải xếp hàng chờ ThreadPool nhả thread chậm (hill-climbing 500ms/thread).",
			"interview_say": "Triệu chứng kinh điển của ThreadPool starvation: kiểm tra bằng dotnet-counters / dump stack tìm .Result, .Wait() hoặc lock giữ lâu qua I/O.",
		},
		{
			"scenario": "App chạy bình thường ở Dev nhưng lên Staging báo lỗi 'Cannot consume scoped service AppDbContext from singleton NotificationWorker'.",
			"options": [
				"Lỗi Captive Dependency; inject IServiceScopeFactory vào Singleton và tạo scope mỗi lần xử lý",
				"Đổi AppDbContext thành Singleton là chạy ngay",
				"Tắt ValidateScopes ở toàn bộ môi trường",
				"Chuyển NotificationWorker sang kiểu struct",
			],
			"answer": 0,
			"why": "Nếu đổi DbContext sang Singleton sẽ bị lỗi concurrency (DbContext không thread-safe) và stale ChangeTracker.",
			"interview_say": "Dùng IServiceScopeFactory.CreateAsyncScope() bên trong BackgroundService/Singleton để tạo DbContext mới cho mỗi job.",
		},
		{
			"scenario": "Một endpoint báo cáo chỉ trả về 20 dòng nhưng RAM server tăng vọt thêm 1.5GB mỗi lần có người gọi.",
			"options": [
				"Gọi .ToList() quá sớm hoặc nhận IEnumerable trước khi .Where/.Take, làm kéo cả bảng về RAM; plus quên AsNoTracking()",
				"Dùng ValueTask thay vì Task",
				"Dùng Record thay vì Class",
				"Thiếu ConfigureAwait(false) trong Minimal API",
			],
			"answer": 0,
			"why": "Lọc trên IEnumerable diễn ra ở client (LINQ to Objects) sau khi đã tải toàn bộ hàng triệu dòng vào RAM + EF ChangeTracker.",
			"interview_say": "Kiểm tra lại kiểu trả về (giữ IQueryable trước ToListAsync), thêm AsNoTracking() và Select() projection chỉ lấy cột cần thiết.",
		},
		{
			"scenario": "Mỗi lần deploy phiên bản mới lên Kubernetes (rolling update), người dùng gặp vài chục lỗi 502 Bad Gateway trong 5 giây đầu!",
			"options": [
				"Pod tắt quá nhanh trước khi Load Balancer/kube-proxy rút IP; thêm preStop sleep 5s + ShutdownTimeout + Graceful Shutdown",
				"Do GC Gen 2 chạy lúc khởi động app",
				"Do thiếu AsNoTracking() trong EF Core",
				"Do IHttpClientFactory giữ socket quá lâu",
			],
			"answer": 0,
			"why": "SIGTERM tới pod song song với việc kube-proxy cập nhật iptables; nếu Kestrel đóng port ngay lập tức, traffic đang bay tới sẽ bị 502.",
			"interview_say": "Xử lý bằng Graceful Shutdown (ShutdownTimeout) kết hợp lifecycle preStop sleep vài giây để drain hết in-flight requests.",
		},
	],
	"deeps": [
		{
			"id": "dnd1",
			"title": "Case Study: Tối ưu API .NET từ 450 RPS lên 12.000 RPS",
			"sections": [
				("1. Nút thắt ban đầu", "API dùng `new HttpClient()` mỗi request, EF Core query có `.Include()` 4 bảng kèm tracking mặc định, và một hàm helper gọi `.GetAwaiter().GetResult()`."),
				("2. Gỡ 3 nút thắt", "1) Chuyển sang `IHttpClientFactory` + `Polly` hedging/timeout. 2) Chuyển EF Core sang `AsNoTracking()` + `Select()` projection (hoặc Dapper cho hot read). 3) Sửa toàn bộ sang `async/await` + `CancellationToken`."),
				("3. Tối ưu bộ nhớ", "Thay `string.Split` và `byte[]` tạm trên hot path bằng `Span<char>` và `ArrayPool<byte>.Shared`, giảm 80% Gen 0/LOH allocations."),
			],
			"code": "await using var scope = _scopeFactory.CreateAsyncScope();\nvar db = scope.ServiceProvider.GetRequiredService<AppDbContext>();",
			"qa_q": "Khi nào nên dùng Task<T> và khi nào dùng ValueTask<T>?",
			"qa_a": "Mặc định dùng Task<T> vì an toàn (await nhiều lần, kết hợp Task.WhenAll dễ). Chỉ dùng ValueTask<T> ở hot path có tỷ lệ hoàn thành đồng bộ cao (vd: đọc Cache trúng 95% không cần cấp phát Task trên Heap).",
		},
	],
	"quizzes": [
		{"id": "dnq1", "q": "Điều gì xảy ra nếu inject một Scoped service (như DbContext) trực tiếp vào constructor của Singleton?", "options": ["Gây lỗi Captive Dependency (Scoped bị giữ sống suốt đời như Singleton)", "Tự động tạo DbContext mới mỗi request", "CLR chuyển Singleton thành Transient", "Không có ảnh hưởng gì"], "answer": 0, "explain": "Singleton chỉ được khởi tạo 1 lần nên nó giữ chặt instance Scoped đầu tiên mãi mãi. Hãy dùng IServiceScopeFactory."},
		{"id": "dnq2", "q": "Khi nào nên dùng `AsNoTracking()` trong EF Core?", "options": ["Khi truy vấn chỉ để đọc/hiển thị dữ liệu (không UPDATE/DELETE)", "Khi cần Update entity ngay sau đó", "Khi muốn khoá bảng ở Serializable", "Chỉ dùng cho Stored Procedure"], "answer": 0, "explain": "AsNoTracking() bỏ qua bước lưu snapshot vào ChangeTracker, giúp nhanh hơn và tốn ít RAM hơn rõ rệt."},
		{"id": "dnq3", "q": "Vì sao không nên tạo `new HttpClient()` cho mỗi HTTP request trong .NET?", "options": ["Gây cạn kiệt Socket (Socket Exhaustion ở trạng thái TIME_WAIT)", "HttpClient không hỗ trợ HTTPS", "HttpClient tự chặn thread chính", "HttpClient không hỗ trợ JSON"], "answer": 0, "explain": "Mỗi instance HttpClient tạo handler/socket pool riêng; đóng xong OS vẫn giữ TIME_WAIT nhiều phút. Dùng IHttpClientFactory."},
		{"id": "dnq4", "q": "Trong .NET GC, một object có kích thước >= 85.000 bytes sẽ được đưa vào vùng nào?", "options": ["LOH (Large Object Heap)", "Stack", "Gen 0", "ThreadPool"], "answer": 0, "explain": "Large Object Heap ít được compact hơn Gen 0/1 nên tạo mảng lớn liên tục dễ gây phân mảnh bộ nhớ; nên dùng ArrayPool<T>."},
		{"id": "dnq5", "q": "Từ khoá `await` trong C# thực chất làm gì khi gọi I/O (như gọi DB)?", "options": ["Giải phóng Thread hiện tại về ThreadPool trong lúc chờ I/O hoàn tất", "Tạo ngay 1 OS Thread mới để chạy song song", "Khoá CPU 100% ở vòng lặp while", "Chuyển code sang chạy trên GPU"], "answer": 0, "explain": "Async I/O không tạo thread mới mà trả thread về pool nhờ IOCP/epoll, giúp phục vụ hàng nghìn kết nối đồng thời."},
		{"id": "dnq6", "q": "Trong ASP.NET Core, thứ tự chuẩn của bộ 3 Middleware bảo mật là gì?", "options": ["UseRouting -> UseAuthentication -> UseAuthorization", "UseAuthorization -> UseAuthentication -> UseRouting", "UseAuthentication -> UseRouting -> UseExceptionHandler", "Thứ tự nào cũng được vì DI tự sắp xếp"], "answer": 0, "explain": "Routing xác định endpoint, Authentication xác định danh tính User, Authorization mới kiểm tra quyền truy cập endpoint đó."},
		{"id": "dnq7", "q": "Khi muốn dùng Global Exception Handling chuẩn .NET 8+ trả về RFC ProblemDetails, ta implement interface nào?", "options": ["IExceptionHandler kết hợp AddProblemDetails()", "IDisposable", "IHostedService", "IActionFilter bắt buộc ở mọi Controller"], "answer": 0, "explain": "IExceptionHandler.TryHandleAsync() chạy ở middleware đầu pipeline, bắt mọi unhandled exception gọn gàng."},
		{"id": "dnq8", "q": "Công cụ nào của .NET CLI dùng để chụp ảnh heap tìm nguyên nhân Memory Leak nhẹ nhất trên production?", "options": ["dotnet-gcdump collect", "dotnet build --release", "dotnet ef migrations add", "Console.WriteLine(GC.GetTotalMemory)"], "answer": 0, "explain": "dotnet-gcdump tạo file dump rất nhỏ chỉ chứa đồ thị tham chiếu object (GC Roots) để tìm leak mà không làm treo app lâu như full dump."},
	],
	"interviews": [
		{
			"q": "Giải thích lỗi Captive Dependency trong ASP.NET Core DI và cách xử lý khi một Singleton (ví dụ BackgroundService) cần dùng DbContext?",
			"rubric": [
				("Định nghĩa Captive Dependency (Singleton giữ Scoped)", ["captive", "singleton", "scoped", "giữ", "sống mãi"]),
				("Hậu quả (rò rỉ RAM / lỗi thread-safe DbContext)", ["thread", "leak", "rò rỉ", "concurrency", "stale", "dbcontext"]),
				("Cách sửa: IServiceScopeFactory.CreateScope()", ["iservicescopefactory", "createscope", "createasyncscope", "scope"]),
			],
			"model_answer": "Captive Dependency xảy ra khi một service vòng đời dài (Singleton) inject trực tiếp một service vòng đời ngắn (Scoped như DbContext), làm DbContext bị giữ sống mãi gây lỗi concurrency và memory leak. Cách chuẩn là inject IServiceScopeFactory vào Singleton/BackgroundService và gọi CreateScope()/CreateAsyncScope() mỗi lần xử lý.",
		},
		{
			"q": "Tại sao nói `async/await` giúp tăng khả năng chịu tải (scalability) của Web API chứ không làm 1 tác vụ CPU nhanh hơn?",
			"rubric": [
				("Trả Thread về ThreadPool khi chờ I/O", ["threadpool", "thread", "trả", "giải phóng", "i/o", "iocp"]),
				("Phân biệt I/O-bound vs CPU-bound", ["i/o", "cpu", "state machine", "throughput"]),
				("Tránh .Result / .Wait() gây ThreadPool starvation", [".result", ".wait", "starvation", "deadlock"]),
			],
			"model_answer": "Với tác vụ I/O-bound (DB, HTTP), await biên dịch thành State Machine và trả Thread hiện tại về ThreadPool trong lúc chờ phần cứng/mạng, nhờ đó ít thread vẫn phục vụ được hàng nghìn request đồng thời. Với CPU-bound, await không làm tính toán nhanh hơn. Cần tránh .Result/.Wait() vì sẽ block thread gây ThreadPool Starvation.",
		},
		{
			"q": "Trình bày cách thiết kế Middleware Pipeline & Global Exception Handling chuẩn trong ASP.NET Core?",
			"rubric": [
				("Thứ tự Pipeline (ExceptionHandler -> Routing -> Auth -> Authz -> Endpoints)", ["exception", "routing", "authentication", "authorization", "thứ tự", "fifo"]),
				("Short-circuit & Convention Middleware là Singleton", ["short-circuit", "singleton", "imiddleware", "invokeasync", "next"]),
				("IExceptionHandler (.NET 8) + ProblemDetails + traceId", ["iexceptionhandler", "problemdetails", "traceid", "rfc"]),
			],
			"model_answer": "Pipeline chạy theo mô hình ống lồng nhau (FIFO lúc vào, LIFO lúc ra): đặt UseExceptionHandler ở đầu tiên để bắt mọi lỗi, tiếp theo là Routing -> CORS -> Authentication -> Authorization -> RateLimiter -> Endpoints. Với lỗi toàn cục dùng IExceptionHandler (.NET 8+) kết hợp AddProblemDetails() để trả JSON chuẩn kèm traceId, không lộ stack trace.",
		},
		{
			"q": "Khi service .NET trên production bị tăng RAM liên tục (Memory Leak) hoặc treo ThreadPool, bạn dùng công cụ và quy trình gì để điều tra?",
			"rubric": [
				("Dùng dotnet-counters kiểm tra metrics realtime", ["dotnet-counters", "threadpool", "queue", "gen 2", "loh"]),
				("Dùng dotnet-gcdump / dotnet-dump / dotnet-trace", ["dotnet-gcdump", "dotnet-dump", "dotnet-trace", "gc root"]),
				("Nguyên nhân phổ biến (.Result, event/timer/DbContext/LOH)", [".result", ".wait", "dispose", "event", "loh", "static", "cache"]),
			],
			"model_answer": "1) Chạy `dotnet-counters monitor` xem `threadpool-queue-length` (nếu tăng -> ThreadPool starvation do `.Result`/`.Wait()`, dùng `dotnet-trace` bắt stack) và `gen-2-gc-count`/`loh-size`. 2) Nếu RAM tăng không hạ, chạy `dotnet-gcdump collect` soi GC Root xem event handler, `CancellationTokenSource`, static collection hoặc `IMemoryCache` thiếu SizeLimit nào đang giữ object.",
		},
	],
	"facts": [
		{"kind": "FACT", "title": "String là Immutable — nối chuỗi tạo rác Gen 0", "body": "Mỗi lần cộng string trong vòng lặp tạo 1 object mới trên Heap. Với >5–10 lần nối, dùng StringBuilder hoặc string.Create().", "tip": "Trên hot path parsing, dùng ReadOnlySpan<char> thay cho .Split() và .Substring() để 0-alloc."},
		{"kind": "TIP", "title": "Đừng dùng async void (trừ Event Handler)", "body": "async void không trả về Task nên người gọi không await được và mọi Exception ném ra sẽ làm sập luôn toàn bộ process!", "tip": "Luôn trả về Task hoặc ValueTask; nếu cần fire-and-forget an toàn, đẩy vào Channel<T> + BackgroundService."},
		{"kind": "FACT", "title": "ConcurrentDictionary.GetOrAdd có thể chạy factory 2 lần!", "body": "Nếu 2 thread cùng gọi GetOrAdd với 1 key chưa có, valueFactory có thể chạy song song ở cả 2 thread (chỉ 1 kết quả được lưu).", "tip": "Nếu tạo resource đắt tiền (connection/lock), bọc value bằng Lazy<T> bên trong ConcurrentDictionary."},
		{"kind": "TIP", "title": "throw vs throw ex trong catch", "body": "'throw ex;' xoá sạch stack trace gốc từ dòng gây lỗi, khiến debug production mù tịt; 'throw;' giữ nguyên stack trace ban đầu.", "tip": "Luôn viết 'throw;' khi ném lại exception, và dùng ExceptionDispatchInfo nếu cần ném lại cross-thread."},
		{"kind": "FACT", "title": "Boxing biến Value Type thành Heap Allocation", "body": "Ép int/struct sang object hoặc interface (như truyền int vào string.Format(object)) tạo bản sao trên Heap và tăng GC.", "tip": "Dùng Generics <T> hoặc StringInterpolation hiện đại ($'...') trong .NET 6+ (DefaultInterpolatedStringHandler) để tránh boxing."},
		{"kind": "TIP", "title": "EF Core Compiled Queries cho hot path", "body": "Mỗi lần chạy LINQ bình thường EF Core phải dịch Expression Tree sang SQL (tốn CPU). EF.CompileAsyncQuery biên dịch sẵn kế hoạch dịch 1 lần duy nhất.", "tip": "Với query chạy hàng nghìn lần/giây, EF.CompileAsyncQuery giúp giảm đáng kể CPU app server."},
		{"kind": "FACT", "title": "Task.WhenAll vs Parallel.ForEachAsync", "body": "Task.WhenAll hay dùng để chờ vài tác vụ I/O khác nhau chạy song song; nhưng nếu chạy cho 10.000 item sẽ nổ socket/DB connection! `Parallel.ForEachAsync` có sẵn `MaxDegreeOfParallelism` giới hạn độ song song an toàn.", "tip": "Luôn giới hạn concurrency bằng `Parallel.ForEachAsync` (hoặc `SemaphoreSlim`) khi fan-out tới DB/HTTP ngoài."},
		{"kind": "TIP", "title": "POH (Pinned Object Heap) từ .NET 5+", "body": "Mảng buffer cố định cho I/O/interop nếu pin ở Gen 0 sẽ cản trở GC compact. `GC.AllocateArray<byte>(n, pinned: true)` cấp phát thẳng vào POH riêng biệt, giúp GC làm việc cực mượt.", "tip": "Nhắc tới POH + ArrayPool<T> khi phỏng vấn về I/O hiệu năng cao."},
	],
	"whynots": [
		{
			"tag": "Async",
			"q": "Tại sao `async/await` không tạo luôn 1 OS Thread mới cho mỗi request cho dễ?",
			"physics": "Mỗi OS Thread mặc định ngốn ~1MB Stack RAM và tốn hàng nghìn CPU chu kỳ cho OS context switching. Nếu có 10.000 kết nối đồng thời, tạo 10.000 thread làm sập RAM và CPU chỉ bận chuyển ngữ cảnh.",
			"senior": "Async State Machine trả Thread về ThreadPool khi chờ I/O qua IOCP/epoll, giúp vài chục thread phục vụ hàng chục nghìn request I/O đồng thời.",
			"exception": "Tác vụ thuần CPU nặng (encode video, ML) không có I/O thì nên offload sang worker/Task.Run có giới hạn concurrency.",
		},
		{
			"tag": "HttpClient",
			"q": "Tại sao không dùng `using (var c = new HttpClient())` mỗi lần gọi API để tự giải phóng?",
			"physics": "Khi `Dispose()` HttpClient, OS đóng kết nối TCP nhưng vẫn giữ socket ở trạng thái `TIME_WAIT` (1–4 phút). Gọi vài trăm request/giây sẽ cạn sạch ephemeral ports -> ném `SocketException`!",
			"senior": "Dùng `IHttpClientFactory` (pool sẵn `HttpMessageHandler` và xoay DNS mỗi 2 phút) hoặc `SocketsHttpHandler` với `PooledConnectionLifetime`.",
			"exception": "Script CLI chạy 1 lần rồi tắt hẳn không cần `IHttpClientFactory`.",
		},
		{
			"tag": "DI",
			"q": "Tại sao không đăng ký mọi service là `Transient` hoặc mọi service là `Singleton`?",
			"physics": "`Transient` tạo mới liên tục gây rác Gen 0/1 cho GC; `Singleton` dùng chung state xuyên request nên nếu giữ `DbContext` (Scoped) sẽ gây Captive Dependency, memory leak và crash vì DbContext không thread-safe.",
			"senior": "Stateless helper -> Singleton; Request-scoped (DbContext, UnitOfWork, UserContext) -> Scoped; Lightweight stateful ngắn -> Transient.",
			"exception": "Không ngoại lệ với DbContext: luôn là Scoped (hoặc `IDbContextFactory` trong BackgroundService).",
		},
		{
			"tag": "MSA/Sync",
			"q": "Tại sao Order Service không gọi HTTP thẳng sang Payment, Inventory, Email, Loyalty cùng lúc?",
			"physics": "Gọi chuỗi HTTP đồng bộ nhân xác suất lỗi theo tích (chỉ cần Email Service chậm 5s -> toàn bộ Checkout treo 5s và chết dây chuyền / Cascading Failure).",
			"senior": "Chỉ giữ bước bắt buộc (vd: giữ kho/thanh toán) đồng bộ ngắn có Timeout + Circuit Breaker; các tác vụ phụ (Email, Loyalty, Analytics) đẩy qua Message Queue (MassTransit/RabbitMQ/Kafka).",
			"exception": "Tác vụ cần kết quả tức thì để hiển thị ngay trên màn hình hiện tại (như check tồn kho lúc bấm Mua) vẫn gọi đồng bộ kèm Timeout ngắn.",
		},
		{
			"tag": "Outbox/Inbox",
			"q": "Trong .NET MSA, EF Core có sẵn Outbox không và tại sao cần cả Outbox lẫn Inbox?",
			"physics": (
				"1) EF Core **KHÔNG có sẵn Outbox built-in**. Nếu app tự gọi `await db.SaveChangesAsync()` rồi mới `await publishEndpoint.Publish(...)`, app có thể crash đúng giữa 2 dòng -> mất event (Dual-Write).\n"
				"2) Ở chiều ngược lại, Broker đảm bảo At-Least-Once nên có thể gửi trùng message -> Consumer chạy handler 2 lần (trừ tiền 2 lần!)."
			),
			"senior": "Dùng thư viện **MassTransit** (`MassTransit.EntityFrameworkCoreIntegration` với `cfg.AddEntityFrameworkOutbox<AppDbContext>(o => o.UseBusOutbox())`), **DotNetCore.CAP**, hoặc tự tạo bảng `OutboxMessages` chung transaction + `BackgroundService` / Debezium CDC; Consumer dùng bảng `InboxState` / Idempotency theo `MessageId`.",
			"exception": "Event thông báo không quan trọng (realtime UI typing) không cần Outbox/Inbox.",
		},
		{
			"tag": "Resilience",
			"q": "Tại sao Retry ngay lập tức 3–5 lần khi service kia lỗi lại làm hệ thống chết nặng hơn?",
			"physics": "Khi downstream đang quá tải (CPU 100%), nếu 1.000 client đồng loạt retry ngay lập tức sẽ nhân lưu lượng lên 3.000–5.000 RPS (Retry Storm / Thundering Herd) khiến service kia không bao giờ hồi phục nổi!",
			"senior": "Dùng Polly: **Exponential Backoff + Jitter** (giãn thời gian ngẫu nhiên) kết hợp **Circuit Breaker** (ngắt mạch tạm thời khi tỷ lệ lỗi vượt ngưỡng) và chỉ retry lỗi tạm thời (5xx/timeout), KHÔNG retry 400/409.",
			"exception": "Các thao tác ghi KHÔNG idempotent tuyệt đối không tự động retry trừ khi có Idempotency-Key.",
		},
		{
			"tag": "MQ/Ordering",
			"q": "Tại sao tăng 10 Consumer đọc Kafka/RabbitMQ lại làm đơn hàng bị xử lý sai thứ tự (`PAID` trước `CREATED`)?",
			"physics": "Nếu các event của cùng 1 `orderId` rơi vào nhiều Partition khác nhau hoặc nhiều worker lấy song song không theo key, worker xử lý `PAID` có thể chạy xong trước worker xử lý `CREATED`!",
			"senior": "Dùng `orderId` làm Partition Key (Kafka) hoặc Consistent Hash Exchange (RabbitMQ) để mọi event của cùng 1 đơn hàng đi tuần tự vào đúng 1 partition/consumer.",
			"exception": "Event độc lập không phụ thuộc thứ tự (như gửi email marketing) có thể xử lý song song tự do.",
		},
		{
			"tag": "DLQ",
			"q": "Tại sao không để Consumer retry vô hạn 1 message bị lỗi JSON / thiếu field?",
			"physics": "Message lỗi dữ liệu (Poison Pill) sẽ không bao giờ thành công dù retry 1 triệu lần. Nếu cứ đẩy lại đầu queue, nó chiếm 100% worker làm tắc nghẽn toàn bộ các message hợp lệ phía sau!",
			"senior": "Cấu hình `MaxRetryCount` (vd: 3–5 lần) rồi chuyển thẳng sang **Dead Letter Queue (DLQ)** + bắn alert để kỹ sư kiểm tra và replay sau khi sửa bug.",
			"exception": "Không ngoại lệ: mọi production queue bắt buộc phải có DLQ & alert.",
		},
		{
			"tag": "MSA/Gateway",
			"q": "Tại sao không viết luôn Business Logic (tính tiền, kiểm tra kho) vào API Gateway (YARP/Ocelot)?",
			"physics": (
				"1) Single Point of Bottleneck: API Gateway nhận 100% traffic của toàn hệ thống -> nhét DB call/logic vào đây làm tăng latency mọi endpoint và không scale riêng lẻ từng domain được.\n"
				"2) Distributed Monolith: Mọi team đều phải sửa & deploy lại cùng 1 repo Gateway mỗi khi đổi nghiệp vụ."
			),
			"senior": "API Gateway chỉ làm Cross-Cutting Concerns: TLS termination, Auth/JWT verify, Rate Limiting, Routing, Logging/TraceId. Business logic nằm ở từng Microservice.",
			"exception": "Có thể dùng lớp BFF (Backend for Frontend) mỏng riêng để gộp response cho Mobile/Web nếu cần, nhưng không chứa core domain logic.",
		},
		{
			"tag": "Deadlock",
			"q": "Tại sao không gọi `.Result` hoặc `.Wait()` để biến hàm `async` thành đồng bộ khi lười sửa signature?",
			"physics": (
				"1) ThreadPool Starvation: Khi 100 request cùng gọi `.Result`, 100 ThreadPool thread bị block đứng im chờ Task con (mà Task con cũng cần lấy 1 thread từ chính ThreadPool đó để chạy tiếp callback sau `await`!).\n"
				"2) Hill-climbing trễ 500ms: ThreadPool chỉ nhả thêm thread mới chậm rãi (1-2 thread mỗi giây) -> CPU chỉ 5% nhưng toàn bộ API timeout hàng loạt!\n"
				"3) Deadlock trên SynchronizationContext cũ (UI/WPF/ASP.NET Framework)."
			),
			"senior": "Async all the way down (`await` từ Controller xuống tới DB/HTTP) và luôn truyền `CancellationToken`.",
			"exception": "Chỉ ở hàm `Main` (nếu C# cũ chưa có `async Task Main`) hoặc khởi tạo đồng bộ 1 lần lúc app boot chưa có tải.",
		},
		{
			"tag": "ValueTask",
			"q": "Nếu `ValueTask<T>` tiết kiệm cấp phát Heap hơn `Task<T>`, tại sao không thay toàn bộ `Task<T>` bằng `ValueTask<T>`?",
			"physics": (
				"1) `ValueTask<T>` là struct bọc kết quả đồng bộ hoặc `IValueTaskSource` tái sử dụng (pooled). Nếu bạn `await` cùng 1 `ValueTask` 2 lần, hoặc dùng `Task.WhenAll(...)`, hoặc gọi `.GetAwaiter().GetResult()` khi chưa xong -> **Undefined Behavior / Crash / Đọc nhầm dữ liệu của request khác**!\n"
				"2) Kích thước struct `ValueTask<T>` to hơn tham chiếu `Task<T>` (tốn copy stack ở hàm thường)."
			),
			"senior": "Mặc định dùng `Task<T>` cho an toàn; chỉ dùng `ValueTask<T>` ở hot path có tỷ lệ hoàn thành đồng bộ >90% (vd: Cache hit, `ChannelReader`, `Socket.ReceiveAsync`).",
			"exception": "Người gọi `ValueTask<T>` phải `await` đúng 1 lần duy nhất ngay lập tức (hoặc gọi `.AsTask()` nếu cần giữ lại).",
		},
		{
			"tag": "EF Core",
			"q": "Tại sao EF Core query `.Include()` 3-4 bảng con 1-nhiều lại làm chậm và tràn RAM dù SQL đơn giản?",
			"physics": (
				"1) Cartesian Explosion: Nếu 1 Order có 10 Items, 5 Payments, 4 Notes -> câu `LEFT JOIN` đơn lẻ sinh ra `10 × 5 × 4 = 200` dòng lặp lại nguyên dữ liệu Order! Nếu có 1.000 Orders -> DB và EF phải truyền & parse 200.000 dòng thừa.\n"
				"2) ChangeTracker Overhead: Mặc định EF Core tạo bản snapshot từng entity để theo dõi thay đổi -> tốn RAM Gen 2 nếu query chỉ để đọc."
			),
			"senior": "Dùng `AsNoTracking()` + `Select()` projection chỉ lấy DTO cần thiết; nếu buộc phải `Include()` nhiều nhánh 1-nhiều hãy dùng `.AsSplitQuery()`.",
			"exception": "Query cần sửa rồi gọi `SaveChanges()` thì giữ tracking; `Include` 1 bảng con nhỏ không cần `AsSplitQuery`.",
		},
		{
			"tag": "Memory/GC",
			"q": "Tại sao không dùng `string +`, `.Substring()`, `ILogger.LogInformation(...)` bình thường trên hot path 10.000 RPS?",
			"physics": (
				"1) String là Immutable: `.Split()` / `.Substring()` / `+` liên tục tạo hàng triệu object rác đẩy vào Gen 0 -> kích hoạt GC liên tục đốt CPU.\n"
				"2) Mảng buffer/string >= 85.000 bytes rơi thẳng vào **LOH (Large Object Heap)** — LOH ít được compact nên dễ phân mảnh làm tăng vọt RAM tiến trình.\n"
				"3) `logger.LogInformation(\"Order {Id}\", id)` với `int id` gây **Boxing** value type lên Heap và cấp phát mảng `object[]`."
			),
			"senior": "Dùng `ReadOnlySpan<char>` / `ArrayPool<byte>.Shared` (0-alloc) và `[LoggerMessage]` Source Generator của .NET 6+.",
			"exception": "Code nghiệp vụ/CRUD chạy vài request/phút cứ ưu tiên code dễ đọc trước, không cần tối ưu sớm.",
		},
		{
			"tag": "Concurrency",
			"q": "Tại sao `async void` và `ConcurrentDictionary.GetOrAdd(k, factory)` lại là 2 cái bẫy production?",
			"physics": (
				"1) `async void`: Không trả về `Task` nên caller không `await` được; nếu bên trong ném Exception, nó văng thẳng ra ThreadPool/SynchronizationContext và **làm sập (crash) toàn bộ process**!\n"
				"2) `ConcurrentDictionary.GetOrAdd(key, valueFactory)`: Dictionary KHÔNG giữ lock trong lúc chạy `valueFactory` -> nếu 2 thread cùng miss 1 key, `valueFactory` chạy **2 LẦN song song** (dễ leak connection/lock nếu tạo resource đắt tiền!)."
			),
			"senior": "Luôn dùng `async Task` (đẩy fire-and-forget vào `Channel<T>` + `BackgroundService`); bọc `Lazy<T>` trong `ConcurrentDictionary<K, Lazy<V>>` để đảm bảo factory chỉ chạy đúng 1 lần.",
			"exception": "Chỉ được dùng `async void` ở UI Event Handler (`button_Click`) nhưng vẫn phải bọc `try/catch` toàn bộ bên trong.",
		},
		{
			"tag": "Caching",
			"q": "Tại sao chạy 5 Pod Kubernetes không chỉ dùng `IMemoryCache` và vì sao Redis dễ bị Cache Stampede?",
			"physics": (
				"1) Lệch dữ liệu giữa các Pod: Pod A update DB và xoá `IMemoryCache` của Pod A, nhưng Pod B/C/D/E vẫn giữ cache cũ gây sai dữ liệu cho user.\n"
				"2) Cache Stampede (Thundering Herd): Một hot key trên Redis vừa hết hạn (TTL=0) đúng lúc 5.000 request ập tới -> CẢ 5.000 request cùng cache miss và cùng đâm thẳng xuống Postgres đánh sập DB!"
			),
			"senior": "Dùng `HybridCache` (.NET 9) hoặc `IDistributedCache` (Redis) kết hợp Single-flight lock (`SemaphoreSlim` theo key) + Pub/Sub invalidation để chỉ 1 request chui xuống DB nạp lại cache.",
			"exception": "Dữ liệu tĩnh cực ít đổi (danh sách quốc gia, cấu hình chung) có thể cache ở `IMemoryCache` mỗi pod với TTL ngắn.",
		},
		{
			"tag": "EF Core N+1",
			"q": "Tại sao vòng lặp `foreach (var o in orders)` gọi query `GetItems(o.Id)` lại đánh sập DB dù mỗi query chỉ mất 2ms?",
			"physics": (
				"1) N+1 Query Problem: 500 đơn hàng = `1 + 500 = 501` network round-trips tới DB! Kể cả mỗi query chỉ tốn 2ms, tổng thời gian vẫn > 1 giây và chiếm nghẽn Connection Pool.\n"
				"2) Nếu bật Lazy Loading (`UseLazyLoadingProxies()`), lỗi này xảy ra âm thầm ngay khi serializer JSON (System.Text.Json) đọc tới navigation property!"
			),
			"senior": "Tắt Lazy Loading; dùng `.Include()` / `.AsSplitQuery()` hoặc gom IDs rồi query 1 lần (`Where(x => orderIds.Contains(x.OrderId))`), tốt nhất là `.Select()` thẳng sang DTO.",
			"exception": "Không ngoại lệ — luôn tránh N+1 trên mọi endpoint danh sách.",
		},
		{
			"tag": "IQueryable Trap",
			"q": "Tại sao gọi `.ToList()` hoặc ép kiểu `IEnumerable<T>` TRƯỚC `.Where()` lại là thảm hoạ bộ nhớ trong EF Core?",
			"physics": (
				"1) `IQueryable<T>` giữ cây biểu thức (Expression Tree) để EF Core dịch thành SQL `WHERE ...` chạy tại DB.\n"
				"2) Khi bạn gọi `.ToList()`, `.AsEnumerable()` hoặc viết helper nhận `IEnumerable<Order>` rồi mới `.Where(x => x.UserId == 10)` -> EF Core chạy **`SELECT * FROM Orders` kéo toàn bộ 5 triệu dòng về RAM .NET** rồi mới lọc bằng C#!"
			),
			"senior": "Giữ nguyên `IQueryable<T>` trong suốt quá trình `.Where()/.OrderBy()/.Skip()/.Take()` và chỉ gọi `.ToListAsync(ct)` ở bước cuối cùng.",
			"exception": "Khi dữ liệu đã chắc chắn lọc nhỏ (< vài trăm dòng) cần xử lý hàm C# phức tạp không dịch được sang SQL.",
		},
		{
			"tag": "EF Bulk Update",
			"q": "Tại sao cập nhật trạng thái 10.000 dòng không nên load `ToListAsync()` rồi `foreach` sửa + `SaveChangesAsync()`?",
			"physics": (
				"1) Load 10.000 entities vào `DbContext` buộc ChangeTracker cấp phát hàng chục MB RAM chụp snapshot.\n"
				"2) `SaveChangesAsync()` sinh ra tới 10.000 lệnh `UPDATE` riêng lẻ -> chậm và giữ transaction/lock rất lâu."
			),
			"senior": "Dùng **`ExecuteUpdateAsync()` / `ExecuteDeleteAsync()`** (.NET 7+) để dịch thẳng thành 1 câu SQL `UPDATE ... WHERE ...` chạy tức thì ở DB mà không nạp entity vào RAM.",
			"exception": "Khi bắt buộc phải kích hoạt Domain Events / EF Interceptor trên từng entity trong code C#.",
		},
		{
			"tag": "CancellationToken",
			"q": "Tại sao quên truyền `CancellationToken` xuống EF Core / `HttpClient` lại làm cạn tài nguyên server khi user bấm huỷ/F5?",
			"physics": (
				"1) Khi user đóng tab hoặc API Gateway timeout sau 5s, nếu endpoint không truyền `CancellationToken` xuống DB/HTTP -> SQL Server/Postgres **vẫn chạy nốt câu query nặng 30 giây** và giữ connection pool vô ích!\n"
				"2) User bấm F5 liên tục 10 lần -> 10 query ma chạy song song đốt sạch CPU DB."
			),
			"senior": "Luôn nhận `CancellationToken ct` ở mọi Controller/Minimal API action và truyền xuyên suốt xuống `ToListAsync(ct)`, `SaveChangesAsync(ct)`, `HttpClient.SendAsync(..., ct)`.",
			"exception": "Các thao tác commit tài chính đã đi qua điểm không thể quay đầu (nên dùng `CancellationToken.None` ở bước lưu kết quả cuối sau khi bên thứ 3 đã trừ tiền).",
		},
		{
			"tag": "ConfigureAwait",
			"q": "Tại sao trong ASP.NET Core hiện đại không cần rải `.ConfigureAwait(false)` khắp mọi dòng `await`?",
			"physics": (
				"1) Khác ASP.NET Framework cũ / WPF / WinForms, **ASP.NET Core không có `SynchronizationContext`** -> mọi `await` mặc định đã quay lại bất kỳ ThreadPool thread rảnh nào mà không cần `.ConfigureAwait(false)`.\n"
				"2) Rải `.ConfigureAwait(false)` vào code API chỉ làm rối mắt."
			),
			"senior": "Bỏ qua `.ConfigureAwait(false)` trong code ASP.NET Core App/API; chỉ cần viết `.ConfigureAwait(false)` khi viết **Shared NuGet Library** có thể bị app Desktop/WinForms/ASP.NET cũ gọi.",
			"exception": "Code thư viện dùng chung đa nền tảng (SDK/Client library).",
		},
		{
			"tag": "TimeProvider",
			"q": "Tại sao không dùng `DateTime.Now` ở backend mà nên dùng `DateTimeOffset.UtcNow` / `TimeProvider` (.NET 8+)?",
			"physics": (
				"1) `DateTime.Now` lấy múi giờ local của OS/Container (máy dev ở `+07:00`, container Docker/K8s chạy `UTC`) -> lệch 7 tiếng âm thầm và lỗi khi chuyển giờ mùa hè (DST).\n"
				"2) Gọi cứng `DateTime.UtcNow` trong logic nghiệp vụ (hết hạn token, tính phạt trễ hạn) làm không thể unit test giả lập thời gian trôi qua."
			),
			"senior": "Lưu & tính toán mọi mốc thời gian bằng UTC (`DateTimeOffset.UtcNow`), và inject **`TimeProvider`** (.NET 8+) để unit test bằng `FakeTimeProvider` dễ dàng.",
			"exception": "Khi hiển thị ra UI cho user mới convert sang múi giờ người dùng ở frontend/presentation.",
		},
		{
			"tag": "Guid v7",
			"q": "Tại sao dùng `Guid.NewGuid()` làm Primary Key trong DB lại chậm hơn `Guid.CreateVersion7()` (.NET 9)?",
			"physics": (
				"1) `Guid.NewGuid()` tạo **UUIDv4 ngẫu nhiên hoàn toàn** -> khi chèn vào Clustered Index / B-Tree (SQL Server, Postgres), mỗi dòng nhảy vào 1 trang ngẫu nhiên gây **Page Split**, phân mảnh index 50% và tràn WAL.\n"
				"2) `Guid.CreateVersion7()` (.NET 9) đặt 48-bit timestamp tăng dần ở đầu nên chèn tuần tự vào cuối B-Tree!"
			),
			"senior": "Dùng `Guid.CreateVersion7()` (.NET 9+) hoặc thư viện `UUIDNext` / Sequential Guid nếu bắt buộc dùng UUID làm PK.",
			"exception": "Khi cần ID hoàn toàn không đoán được thứ tự thời gian tạo ở URL công khai (nên dùng ID nội bộ + public opaque token).",
		},
		{
			"tag": "Channel vs Blocking",
			"q": "Tại sao làm Worker hàng đợi trong RAM nên dùng `Channel<T>` thay vì `BlockingCollection<T>`?",
			"physics": (
				"1) `BlockingCollection<T>.Take()` **block cứng 1 OS Thread** đứng chờ khi queue rỗng -> lãng phí ~1MB Stack RAM và chiếm slot ThreadPool.\n"
				"2) `System.Threading.Channels.Channel<T>` hỗ trợ `await reader.ReadAsync(ct)` hoàn toàn bất đồng bộ (0 thread bị block khi rỗng) và hỗ trợ `BoundedChannelOptions` chặn OOM khi producer bơm quá nhanh!"
			),
			"senior": "Dùng `Channel.CreateBounded<T>(capacity)` kết hợp `BackgroundService` cho xử lý nền in-process (log batch, telemetry).",
			"exception": "Tác vụ quan trọng không được phép mất khi Pod restart -> bắt buộc đẩy ra Message Broker (RabbitMQ/Kafka) hoặc Outbox, KHÔNG giữ chỉ trong RAM `Channel<T>`.",
		},
		{
			"tag": "Async Lock",
			"q": "Tại sao C# cấm `await` bên trong `lock (...)` và dùng `SemaphoreSlim(1, 1)` sai cách vẫn gây deadlock?",
			"physics": (
				"1) `lock (obj)` (`Monitor.Enter/Exit`) gắn chặt với **Thread ID** cụ thể. Sau `await`, code thường tiếp tục trên 1 Thread khác -> không thể nhả Monitor lock (nếu nhả sai thread sẽ crash) nên compiler C# cấm hẳn!\n"
				"2) Dùng `SemaphoreSlim.WaitAsync()` mà quên đặt `Release()` trong **`finally`** -> chỉ cần 1 exception xảy ra là khóa chết vĩnh viễn toàn bộ request sau!"
			),
			"senior": "Dùng `await _sem.WaitAsync(ct); try { ... } finally { _sem.Release(); }`. Với lock đồng bộ thuần không có `await` trên .NET 9+, dùng `System.Threading.Lock` mới nhanh và nhẹ hơn `object`.",
			"exception": "Không giữ lock in-memory qua nhiều Pod — cần lock phân tán hoặc DB atomic update/Optimistic Concurrency (`RowVersion`).",
		},
		{
			"tag": "Parallel Async",
			"q": "Tại sao không dùng `Parallel.ForEach` để gọi 100 API hoặc query DB song song?",
			"physics": (
				"1) `Parallel.ForEach` thiết kế cho **CPU-bound**: nếu bạn viết `async` bên trong nó sẽ biến thành `async void` (nuốt exception / crash process!), còn nếu dùng `.Result` sẽ gây **ThreadPool Starvation**.\n"
				"2) Dùng `Task.WhenAll(items.Select(CallApiAsync))` không giới hạn lại bắn 10.000 request cùng lúc làm sập Connection Pool / Rate Limit bên kia!"
			),
			"senior": "Dùng **`Parallel.ForEachAsync`** (.NET 6+) với `MaxDegreeOfParallelism = 5..10` để chạy I/O song song có kiểm soát tốc độ và truyền `CancellationToken`.",
			"exception": "Chỉ gọi 2–3 task độc lập ngắn (vd: lấy Profile + lấy Cart) thì `Task.WhenAll` rất gọn.",
		},
		{
			"tag": "Middleware Order",
			"q": "Tại sao đổi sai thứ tự `UseAuthentication()`, `UseAuthorization()`, `UseRateLimiter()`, `UseExceptionHandler()` lại gây lỗ hổng bảo mật hoặc lộ stacktrace?",
			"physics": (
				"1) ASP.NET Core Middleware chạy theo mô hình **Búp bê Nga (Pipeline 2 chiều vào/ra)**.\n"
				"2) Đặt `UseExceptionHandler()` sau `MapControllers()` -> lỗi trong Controller không được bắt!\n"
				"3) Đặt `UseAuthorization()` trước `UseAuthentication()` -> `HttpContext.User` chưa được parse từ JWT -> luôn trả `401/403`!\n"
				"4) Đặt `UseRateLimiter()` sau middleware tốn DB/Auth nặng -> kẻ tấn công vẫn đốt sạch CPU trước khi bị chặn."
			),
			"senior": "Thứ tự chuẩn: `UseExceptionHandler` -> `UseHttpsRedirection` -> `UseRouting` -> `UseCors` -> `UseRateLimiter` -> `UseAuthentication` -> `UseAuthorization` -> `MapControllers`.",
			"exception": "Nếu Rate Limit theo `UserId` (sau khi parse JWT), phải đặt `UseRateLimiter()` sau `UseAuthentication()`.",
		},
		{
			"tag": "Rate Limit",
			"q": "Tại sao `FixedWindowRateLimiter` trong `AddRateLimiter` vẫn cho phép lọt gấp đôi traffic và vô dụng khi chạy nhiều Pod?",
			"physics": (
				"1) **Boundary Burst**: Giới hạn 100 req/phút; attacker gửi 100 req lúc `00:59` và 100 req lúc `01:01` -> tổng **200 req trong 2 giây** lọt qua ngon lành!\n"
				"2) `AddRateLimiter` mặc định lưu bộ đếm trong **RAM từng Pod** -> scale lên 10 Pod thì giới hạn tự nhân 10 lần."
			),
			"senior": "Dùng **Sliding Window / Token Bucket** tại API Gateway (YARP/Envoy/Nginx) kết hợp **Redis** (atomic Lua script) để đồng bộ limit toàn cụm.",
			"exception": "Bảo vệ cục bộ chống crash 1 Pod cụ thể (Concurrency Limiter / Bulkhead) vẫn dùng tốt ở từng service.",
		},
		{
			"tag": "Graceful Shutdown",
			"q": "Tại sao không cấu hình Graceful Shutdown khi deploy Kubernetes Rolling Update lại gây lỗi `502 Bad Gateway` và rớt đơn hàng?",
			"physics": (
				"1) Khi K8s gửi `SIGTERM` cho Pod, quá trình rút IP Pod khỏi Service/Ingress diễn ra **bất đồng bộ** (mất 1–3 giây).\n"
				"2) Nếu app tắt ngay lập tức trong 0ms, các request vừa bay tới hoặc đang ghi DB giữa chừng bị cắt kết nối TCP -> trả `502` và làm hỏng state!"
			),
			"senior": "Thêm `preStop: sleep 5` trên K8s để Load Balancer kịp ngắt traffic mới; trong .NET tăng `HostOptions.ShutdownTimeout` (vd: 30s) để Kestrel xử lý nốt request đang chạy và `BackgroundService` dừng an toàn qua `stoppingToken`.",
			"exception": "Môi trường dev local.",
		},
		{
			"tag": "Kestrel Sync IO",
			"q": "Tại sao Kestrel mặc định ném `InvalidOperationException` khi bạn gọi `Request.Body.Read()` hoặc `StreamReader.ReadToEnd()` đồng bộ?",
			"physics": (
				"1) Đọc/ghi HTTP Stream đồng bộ block cứng ThreadPool thread chờ gói tin TCP từ mạng chậm (Slowloris attack chỉ cần vài trăm kết nối chậm là treo sạch ThreadPool server!).\n"
				"2) Từ .NET Core 3.0+, Kestrel tắt `AllowSynchronousIO` để bảo vệ hiệu năng."
			),
			"senior": "Luôn dùng `await reader.ReadToEndAsync(ct)` / `await JsonSerializer.DeserializeAsync(..., ct)`; tuyệt đối không bật `AllowSynchronousIO = true` làm workaround.",
			"exception": "Thư viện legacy bên thứ 3 không có bản async (nên tách ra service riêng hoặc nâng cấp thư viện).",
		},
		{
			"tag": "Saga Style",
			"q": "Trong Microservices, khi nào Saga Choreography (bắn event dây chuyền) biến thành 'cơn ác mộng' và phải chuyển sang Orchestration?",
			"physics": (
				"1) **Choreography** (Order -> Payment -> Inventory -> Shipping tự nghe event của nhau): Khi luồng chỉ 2–3 bước thì gọn, nhưng lên 6–8 bước kèm luồng bù trừ (Compensating) khi lỗi -> không ai biết tổng thể luồng đang ở đâu, dễ tạo vòng lặp sự kiện ẩn!\n"
				"2) Thay đổi thứ tự 1 bước buộc sửa & deploy đồng loạt nhiều service."
			),
			"senior": "Luồng phức tạp nhiều bước/timeout/compensation dùng **Saga Orchestration** (vd: MassTransit State Machine / Temporal) để tập trung trạng thái và luật rẽ nhánh ở 1 chỗ rõ ràng.",
			"exception": "Các side-effect đơn giản 1 chiều (OrderCreated -> SendEmail + UpdateAnalytics) dùng Choreography cực kỳ gọn nhẹ.",
		},
		{
			"tag": "Idempotency Key",
			"q": "Tại sao API `POST /payments` hoặc `POST /orders` bắt buộc phải có `Idempotency-Key` dù DB đã có Transaction?",
			"physics": (
				"1) Mobile chạy mạng 4G chập chờn: Server đã trừ tiền & commit DB xong, nhưng gói HTTP `200 OK` bị rớt trên đường trả về.\n"
				"2) Client thấy Timeout nên tự động bấm Gửi lại (Retry) -> Server nhận như 1 request mới và **trừ tiền lần thứ 2**!"
			),
			"senior": "Client gửi header `Idempotency-Key` (UUID); Server kiểm tra/lưu key (Redis/DB Unique Constraint) gắn với kết quả response -> nếu trùng key thì trả lại đúng response cũ, KHÔNG chạy lại nghiệp vụ.",
			"exception": "Các API đọc (`GET`) hoặc `PUT/DELETE` đã tự idempotent theo bản chất.",
		},
		{
			"tag": "Fencing Token",
			"q": "Tại sao dùng Redis Distributed Lock (`SET key val NX PX 10000`) vẫn có thể bị 2 Pod ghi đè dữ liệu của nhau?",
			"physics": (
				"1) Pod A giữ Redis Lock (TTL 10s), chuẩn bị ghi DB thì gặp **GC Pause (Stop-the-World)** hoặc lag mạng 12 giây.\n"
				"2) Hết 10s Redis tự nhả lock -> Pod B lấy được lock và ghi DB xong.\n"
				"3) Pod A tỉnh dậy tiếp tục ghi đè lên dữ liệu của Pod B mà không hề biết lock của mình đã hết hạn!"
			),
			"senior": "Kết hợp **Fencing Token** (số thứ tự tăng dần từ lock service) hoặc **Optimistic Concurrency (`RowVersion` / `xmin`)** ở tầng DB để DB từ chối mọi lượt ghi mang token cũ hơn.",
			"exception": "Tác vụ chỉ để tối ưu tránh làm trùng việc vô hại (như gửi thông báo hoặc warm cache).",
		},
		{
			"tag": "Trace Propagation",
			"q": "Tại sao dùng OpenTelemetry Tracing cho HTTP thấy đủ dấu vết, nhưng cứ qua RabbitMQ/Kafka là đứt gãy mất `TraceId`?",
			"physics": (
				"1) HTTP tự động truyền header W3C `traceparent` qua `HttpClient`.\n"
				"2) Khi đẩy message qua Broker, nếu Producer không nhét `traceparent` vào Message Headers và Consumer không trích xuất (`ActivityContext`) để nối tiếp Span -> mỗi service sinh ra 1 `TraceId` mới rời rạc!"
			),
			"senior": "Dùng thư viện có tích hợp sẵn OpenTelemetry propagation (như MassTransit / Confluent.Kafka instrumentation) hoặc tự inject/extract `Activity.Current.Id` qua Message Headers.",
			"exception": "Không ngoại lệ trong hệ thống Microservices production cần debug latency/lỗi xuyên service.",
		},
		{
			"tag": "gRPC vs REST",
			"q": "Tại sao giao tiếp nội bộ giữa các Microservice tải cao lại ưu tiên gRPC thay vì REST/JSON, nhưng vẫn giữ REST ở biên ngoài?",
			"physics": (
				"1) REST/JSON tuần tự hoá text (tốn CPU parse chuỗi, payload lớn) và thường chạy HTTP/1.1 dễ nghẽn connection.\n"
				"2) **gRPC** dùng **Protobuf nhị phân** (nhỏ hơn 3–10 lần, serialize cực nhanh) + **HTTP/2 Multiplexing** (nhiều request chạy song song trên 1 kết nối TCP)."
			),
			"senior": "Public API cho Web/Mobile dùng **REST/JSON** (dễ debug, tương thích trình duyệt/CDN); Internal Service-to-Service gọi nhiều/latency thấp dùng **gRPC**.",
			"exception": "Service nội bộ traffic thấp (< vài chục RPS) thì REST/JSON vẫn đủ tốt và dễ debug bằng curl/Postman.",
		},
		{
			"tag": "Health Probes",
			"q": "Tại sao cho Kubernetes Liveness Probe (`/healthz`) kiểm tra luôn Postgres và Redis lại gây sập dây chuyền toàn cụm?",
			"physics": (
				"1) Nếu Postgres bị giật mạng 3 giây -> `/healthz` trả `503` -> Kubernetes tưởng tất cả 20 Pod API bị treo nên **Restart đồng loạt cả 20 Pod**!\n"
				"2) Khi DB vừa hồi phục, 20 Pod cùng khởi động lại tạo bão connection & warm-up cache làm DB sập tiếp (Death Spiral)!"
			),
			"senior": "Tách rõ 2 probe: **Liveness (`/healthz`)** chỉ check app còn sống/không deadlock (`200 OK`); **Readiness (`/readyz`)** mới check Postgres/Redis/Broker để K8s tạm rút Pod khỏi Load Balancer mà KHÔNG restart Pod.",
			"exception": "Chỉ cho Liveness fail khi chính tiến trình app bị kẹt vĩnh viễn không thể tự phục hồi (Deadlock / corrupted state).",
		},
	],
}
