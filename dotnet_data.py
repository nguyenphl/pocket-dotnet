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
			"title": "EF Core: IQueryable, AsSplitQuery, N+1 & ExecuteUpdateAsync",
			"steps": [
				{
					"tag": "Bản chất",
					"heading": "IQueryable dịch sang SQL; IEnumerable kéo cả bảng lên RAM!",
					"body": (
						"1) `IQueryable<T>` giữ Expression Tree: mọi `.Where()`, `.OrderBy()`, `.Take()` được EF Core biên dịch thành 1 câu SQL `SELECT ... WHERE ... LIMIT` chạy ngay tại DB.\n"
						"2) Nếu gọi `.ToList()` sớm hoặc ép kiểu sang `IEnumerable<T>` trước khi `.Where()`, EF Core tải TOÀN BỘ hàng triệu dòng về RAM app rồi C# mới lọc (Client-side evaluation) -> gây OOM crash!\n"
						"3) Tracking mặc định: EF Core giữ snapshot mọi entity trong ChangeTracker để so sánh lúc `SaveChanges()` -> tốn RAM/CPU nếu chỉ đọc."
					),
					"code": "var users = await db.Users.AsNoTracking()\n  .Where(u => u.IsActive)\n  .Select(u => new UserDto(u.Id, u.Name))\n  .ToListAsync(ct);",
					"takeaway": "Query chỉ đọc dùng AsNoTracking() + Select() projection; tránh kéo full entity không cần thiết.",
				},
				{
					"tag": "Nâng cao",
					"heading": "Cartesian Explosion (AsSplitQuery) & Bulk Update (ExecuteUpdateAsync)",
					"body": (
						"1) `Include()` nhiều nhánh 1-nhiều (vd: Order -> Items + Payments + Notes) sinh `LEFT JOIN` nhân chéo số dòng (10×5×4 = 200 dòng/Order). Dùng `.AsSplitQuery()` để EF tách thành nhiều câu `SELECT` gọn nhẹ, hoặc tốt nhất là `.Select()` thẳng DTO.\n"
						"2) Cập nhật/xoá hàng loạt: đừng load `ToListAsync()` rồi `foreach` + `SaveChangesAsync()` (tốn RAM ChangeTracker + N câu UPDATE). Dùng `ExecuteUpdateAsync()` / `ExecuteDeleteAsync()` (.NET 7+) chạy 1 câu SQL trực tiếp tại DB.\n"
						"3) Hot path lặp lại hàng nghìn lần/s: dùng `EF.CompileAsyncQuery` để cache sẵn Expression Tree -> SQL."
					),
					"code": "var orders = await db.Orders.AsNoTracking()\n  .AsSplitQuery()\n  .Include(o => o.Items)\n  .Include(o => o.Payments)\n  .ToListAsync(ct);\n\nawait db.Orders.Where(o => o.Status == Status.Expired)\n  .ExecuteUpdateAsync(s => s.SetProperty(o => o.Status, Status.Cancelled), ct);",
					"fact": "Lưu ý: ExecuteUpdateAsync() đi thẳng xuống DB nên bỏ qua ChangeTracker, EF Interceptors và Domain Events trong RAM.",
					"takeaway": "AsSplitQuery() chống Cartesian Explosion; ExecuteUpdateAsync() cho bulk update 0-tracking.",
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
					"code": "dotnet-counters monitor -p <PID> --counters System.Runtime\ndotnet-gcdump collect -p <PID>\n\npublic static partial class Log {\n  [LoggerMessage(Level = LogLevel.Information, Message = \"Order {OrderId} paid\")]\n  public static partial void OrderPaid(this ILogger logger, long orderId);\n}",
					"fact": "`[LoggerMessage]` dùng Source Generator (.NET 6+) tạo code log KHÔNG boxing value type, KHÔNG cấp phát mảng `params object[]` như `ILogger.LogInformation(\"Order {Id}\", id)`.",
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
		{
			"id": "dn_locking",
			"level": "adv",
			"title": "[Staff] Locking, Deadlocks & Lock Ordering (.NET 9 / DB)",
			"steps": [
				{
					"tag": "Bản chất",
					"heading": "Circular Wait & Quy tắc Lock Ordering chống Deadlock",
					"body": (
						"Deadlock xảy ra khi 2 luồng/transaction giữ tài nguyên ngược thứ tự nhau: Thread 1 giữ `lock(A)` chờ `lock(B)`, Thread 2 giữ `lock(B)` chờ `lock(A)` -> treo vĩnh viễn!\n"
						"Trong DB (EF Core / Postgres / SQL Server) cũng y hệt: Request 1 chuyển tiền `Acc#10 -> Acc#20` (khóa dòng 10 rồi 20), Request 2 chuyển `Acc#20 -> Acc#10` (khóa dòng 20 rồi 10) -> DB nổ lỗi Deadlock (`40P01` / `1205`)!\n"
						"Cách triệt tiêu Circular Wait: **Deterministic Lock Ordering** — luôn sắp xếp tài nguyên theo ID tăng dần (`OrderBy(x => x.Id)`) trước khi acquire lock hoặc update nhiều dòng."
					),
					"diagram": (
						"DEADLOCK:  T1: lock(A) -> chờ B  |  T2: lock(B) -> chờ A\n"
						"AN TOÀN:   Sort ID tăng dần -> Cả T1 & T2 đều lock(min) rồi lock(max)"
					),
					"code": "var (first, second) = fromId < toId ? (fromId, toId) : (toId, fromId);\nvar accounts = await db.Accounts\n  .Where(a => a.Id == first || a.Id == second)\n  .OrderBy(a => a.Id) // Lock ordering nhất quán!\n  .ToListAsync(ct);",
					"takeaway": "Luôn sắp xếp khóa/ID theo thứ tự cố định (OrderBy) trước khi khóa nhiều object hoặc update nhiều dòng DB.",
				},
				{
					"tag": "Nâng cao",
					"heading": "System.Threading.Lock (.NET 9) vs SemaphoreSlim vs Channel<T>",
					"body": (
						"1) `System.Threading.Lock` (.NET 9+): thay thế `lock(object)` cũ, tối ưu hơn Monitor, hỗ trợ `using (_lock.EnterScope())`. CẤM `await` bên trong vì lock gắn với Thread ID!\n"
						"2) `SemaphoreSlim(1, 1)`: dùng khi vùng critical section CÓ `await` I/O. Bắt buộc `await _sem.WaitAsync(ct)` và `Release()` trong `finally` (quên `finally` = kẹt vĩnh viễn nếu throw).\n"
						"3) `Channel<T>`: khi không muốn khóa lẫn nhau mà muốn tách Producer/Consumer bất đồng bộ, có `BoundedChannelOptions` chống tràn RAM."
					),
					"code": "private readonly Lock _syncLock = new(); // .NET 9\nusing (_syncLock.EnterScope()) { _count++; }\n\nawait _sem.WaitAsync(ct);\ntry { await CallExternalAsync(ct); }\nfinally { _sem.Release(); }",
					"fact": "Với `lock(_syncLock)` trên .NET 9 khi biến kiểu `System.Threading.Lock`, compiler tự gọi `EnterScope()` thay vì `Monitor.Enter`.",
					"takeaway": "Sync ngắn -> System.Threading.Lock (.NET 9); Async gate -> SemaphoreSlim.WaitAsync + finally; Pipeline -> Bounded Channel<T>.",
				},
			],
		},
		{
			"id": "dn_concurrency_idempotency",
			"level": "adv",
			"title": "[Staff] Chống Oversell, RowVersion, Idempotency & Outbox/Inbox",
			"steps": [
				{
					"tag": "Thực chiến",
					"heading": "Chống Oversell: Atomic ExecuteUpdateAsync vs Optimistic Concurrency",
					"body": (
						"Mẫu Read-Then-Write (`FindAsync` -> `if (Stock >= qty)` -> `Stock -= qty` -> `SaveChangesAsync`) CHẮC CHẮN gây Oversell (Lost Update) khi 100 request Flash Sale đọc cùng `Stock = 1`!\n"
						"2 cách xử lý chuẩn:\n"
						"1) **Atomic Conditional Update (`ExecuteUpdateAsync`)**: đẩy điều kiện `Stock >= qty` xuống thẳng `UPDATE ... WHERE Id = @id AND Stock >= @qty`. Nếu `affectedRows == 0` -> hết hàng!\n"
						"2) **Optimistic Concurrency**: gắn `[Timestamp] byte[] RowVersion` (SQL Server) hoặc `uint Version` cấu hình `.IsRowVersion()` (Postgres: tự ánh xạ vào cột `xmin`; `UseXminAsConcurrencyToken()` đã obsolete từ Npgsql 7) hoặc `[ConcurrencyCheck]`. EF thêm `WHERE RowVersion = @old`; nếu có người sửa trước -> ném `DbUpdateConcurrencyException`."
					),
					"code": "var rows = await db.Products\n  .Where(p => p.Id == id && p.Stock >= qty)\n  .ExecuteUpdateAsync(s => s.SetProperty(p => p.Stock, p => p.Stock - qty), ct);\nif (rows == 0) return Results.Conflict(\"Out of stock\");",
					"takeaway": "Trừ kho/số dư tải cao dùng Atomic ExecuteUpdateAsync (WHERE Stock >= qty); cập nhật phức tạp dùng RowVersion/xmin + bắt DbUpdateConcurrencyException.",
				},
				{
					"tag": "MSA",
					"heading": "Idempotency-Key & Outbox (MassTransit/CAP) + Inbox",
					"body": (
						"1) **Idempotency-Key**: DB Transaction KHÔNG chống được việc client mobile retry `POST /payments` do rớt gói response 200 OK. Phải lưu `Idempotency-Key` (Unique Index / Redis) kèm response để trả lại kết quả cũ.\n"
						"2) **Outbox**: EF Core **KHÔNG có sẵn Outbox built-in**! Nếu tự gọi `SaveChangesAsync()` rồi `Publish()` sẽ dính lỗi Dual-Write. Dùng **MassTransit** (`cfg.AddEntityFrameworkOutbox<AppDbContext>(o => o.UseBusOutbox())`), **DotNetCore.CAP**, hoặc tự tạo bảng `OutboxMessages` chung transaction + worker.\n"
						"3) **Inbox**: Broker gửi At-Least-Once có thể trùng message -> Consumer dùng bảng `InboxState` / Unique `MessageId` để đảm bảo xử lý đúng 1 lần."
					),
					"code": "builder.Services.AddMassTransit(x => {\n  x.AddEntityFrameworkOutbox<AppDbContext>(o => {\n    o.UsePostgres();\n    o.UseBusOutbox();\n  });\n});",
					"takeaway": "API ghi cần Idempotency-Key; Event-driven cần Outbox (MassTransit/CAP) + Inbox chống trùng.",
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
		{"id": "dns10", "title": "Lock Ordering & Deadlock", "core": "Khóa nhiều object hoặc update nhiều dòng DB ngược thứ tự ID gây Circular Wait -> Deadlock.", "analogy": "2 người đi vào cầu hẹp từ 2 đầu và không ai chịu lùi; quy ước ai số nhỏ đi trước thì thông suốt.", "one_liner": "Luôn OrderBy(x => x.Id) trước khi acquire nhiều lock hoặc update batch trong DB."},
		{"id": "dns11", "title": "Lock (.NET 9) vs SemaphoreSlim", "core": "System.Threading.Lock dùng EnterScope() cho sync; SemaphoreSlim.WaitAsync() + finally Release() cho async.", "analogy": "Lock là chìa khóa gắn chặt vào tay 1 người (thread); SemaphoreSlim là thẻ ra vào có thể nhờ người khác trả.", "one_liner": "Sync ngắn -> System.Threading.Lock (.NET 9); có await bên trong -> SemaphoreSlim(1, 1) + finally."},
		{"id": "dns12", "title": "Chống Oversell (Stock >= qty)", "core": "Read-Then-Write gây Lost Update; dùng ExecuteUpdateAsync có WHERE Stock >= qty hoặc RowVersion/xmin.", "analogy": "Thay vì đếm hàng trên kệ rồi mới ra quầy trừ, hãy trừ thẳng tại quầy với điều kiện còn đủ hàng.", "one_liner": "Dùng ExecuteUpdateAsync (WHERE Stock >= qty) kiểm tra affectedRows == 0, hoặc IsRowVersion()."},
		{"id": "dns13", "title": "AsSplitQuery & Cartesian Explosion", "core": "Include nhiều nhánh 1-nhiều tạo LEFT JOIN nhân chéo số dòng; AsSplitQuery tách thành nhiều SELECT.", "analogy": "Thay vì in 1 bảng ghép lặp lại thông tin đơn hàng 200 lần, hãy in 1 tờ đơn + 1 tờ chi tiết riêng.", "one_liner": "Dùng Select() DTO là tốt nhất; nếu buộc Include nhiều collection hãy bật AsSplitQuery()."},
		{"id": "dns14", "title": "Outbox (MassTransit/CAP) & Inbox", "core": "EF Core không có Outbox built-in; MassTransit AddEntityFrameworkOutbox lưu event chung DB transaction.", "analogy": "Ghi đơn + bỏ thư vào hòm thư nội bộ trong cùng 1 lúc, rồi có người đi thu gom gửi ra bưu điện.", "one_liner": "Dùng MassTransit EF Outbox / DotNetCore.CAP chống Dual-Write và InboxState chống xử lý trùng."},
		{"id": "dns15", "title": "Idempotency-Key & Fencing Token", "core": "Idempotency-Key chống retry POST tạo trùng đơn; Fencing Token / RowVersion chặn zombie pod sau GC pause.", "analogy": "Số thứ tự giao dịch trên biên lai: thu ngân thấy số cũ đã xử lý thì trả lại biên lai cũ, không thu tiền lại.", "one_liner": "Mọi POST thanh toán/tạo đơn cần Idempotency-Key; distributed lock cần Fencing Token / RowVersion."},
	],
	"twists": [
		{
			"id": "tw_starvation",
			"topic": "Async, Threading & Concurrency",
			"scenario": "Service ASP.NET Core trên production đột nhiên timeout hàng loạt khi traffic tăng, nhưng CPU chỉ 12% và RAM rất dư!",
			"options": [
				"ThreadPool Starvation: đâu đó gọi .Result/.Wait() trên đường xử lý request nên thread cạn, request mới xếp hàng",
				"Gen 0 GC chạy quá dày vì cấp phát nhiều; mỗi lần GC dừng toàn bộ thread nên request bị timeout hàng loạt",
				"AppDbContext đăng ký Singleton nên mọi request chờ chung một connection duy nhất tới database",
				"Thiếu `ConfigureAwait(false)` ở các lời gọi await nên continuation phải chờ SynchronizationContext của ASP.NET Core",
			],
			"answer": 0,
			"why": "Thread bị block đồng bộ khi chờ I/O nên CPU nhàn rỗi, còn request mới phải xếp hàng chờ ThreadPool nhả thêm thread (hill-climbing chỉ thêm rất chậm). ASP.NET Core không có SynchronizationContext nên ConfigureAwait không phải nguyên nhân.",
			"interview_say": "Triệu chứng kinh điển của ThreadPool starvation: dotnet-counters thấy threadpool-queue-length tăng, dotnet-stack/dump tìm .Result, .Wait() hoặc lock giữ qua I/O; ThreadPool.SetMinThreads chỉ là giảm đau tạm thời.",
		},
		{
			"id": "tw_captive_worker",
			"topic": "DI, Lifetimes & Design",
			"scenario": "App chạy bình thường ở Dev nhưng lên Staging báo lỗi 'Cannot consume scoped service AppDbContext from singleton NotificationWorker'.",
			"options": [
				"Captive Dependency: inject IServiceScopeFactory vào Singleton rồi tạo scope cho mỗi lượt xử lý",
				"Đăng ký AppDbContext thành Singleton để Worker và Controller dùng chung một instance cho gọn",
				"Tắt `ValidateScopes` ở mọi môi trường vì cảnh báo này chỉ là lỗi giả của bản build Staging",
				"Đổi NotificationWorker sang Transient để DI tự giải phóng DbContext sau mỗi lần Worker chạy xong",
			],
			"answer": 0,
			"why": "Đổi DbContext sang Singleton sẽ gây lỗi concurrency (DbContext không thread-safe) và ChangeTracker cũ phình dần. BackgroundService đăng ký qua AddHostedService luôn là Singleton nên không thể đổi sang Transient.",
			"interview_say": "Dùng IServiceScopeFactory.CreateAsyncScope() (hoặc IDbContextFactory) bên trong BackgroundService để tạo DbContext mới cho mỗi job; ValidateScopes/ValidateOnBuild giúp bắt lỗi này sớm.",
		},
		{
			"id": "tw_report_oom",
			"topic": "EF Core & Data Access",
			"scenario": "Một endpoint báo cáo chỉ trả về 20 dòng nhưng RAM server tăng vọt thêm 1,5GB mỗi lần có người gọi.",
			"options": [
				"Gọi .ToList()/nhận IEnumerable trước .Where/.Take nên kéo cả bảng về RAM, cộng ChangeTracker vì quên AsNoTracking()",
				"Dùng ValueTask thay vì Task ở tầng repository nên kết quả bị giữ lại trong bộ nhớ tới khi GC Gen 2 mới dọn được",
				"Kiểu Record thay vì Class làm EF Core sao chép toàn bộ entity sang bản sao bất biến cho mỗi dòng đọc về",
				"Thiếu ConfigureAwait(false) trong Minimal API khiến continuation giữ lại toàn bộ response buffer trong bộ nhớ của request",
			],
			"answer": 0,
			"why": "Lọc trên IEnumerable diễn ra ở client (LINQ to Objects) sau khi đã tải toàn bộ hàng triệu dòng vào RAM kèm snapshot của ChangeTracker.",
			"interview_say": "Kiểm tra kiểu trả về (giữ IQueryable tới sát ToListAsync), thêm AsNoTracking() và Select() projection chỉ lấy cột cần thiết; bật LogTo/EF logging để xem SQL thật.",
		},
		{
			"id": "tw_deploy_502",
			"topic": "Resilience & Observability",
			"scenario": "Mỗi lần deploy phiên bản mới lên Kubernetes (rolling update), người dùng gặp vài chục lỗi 502 Bad Gateway trong 5 giây đầu!",
			"options": [
				"Pod tắt trước khi kube-proxy kịp rút IP; thêm preStop sleep 5s + ShutdownTimeout + Graceful Shutdown",
				"GC Gen 2 chạy ngay lúc khởi động app nên Kestrel không nhận được kết nối mới trong vài giây đầu tiên sau khi pod lên",
				"Thiếu AsNoTracking() trong EF Core nên các request đầu tiên sau deploy bị chậm và Gateway cắt kết nối",
				"IHttpClientFactory giữ socket cũ của pod đã tắt nên các lời gọi outbound bị Gateway báo 502 cho client",
			],
			"answer": 0,
			"why": "SIGTERM tới pod song song với việc kube-proxy cập nhật endpoints; nếu Kestrel đóng port ngay, traffic đang bay tới sẽ bị 502.",
			"interview_say": "Graceful Shutdown (HostOptions.ShutdownTimeout, truyền stoppingToken) kết hợp lifecycle preStop sleep vài giây để drain hết in-flight request; readiness probe tách riêng với liveness.",
		},
		{
			"id": "tw_static_dns",
			"topic": "Resilience & Observability",
			"scenario": "Payment API sau load balancer được đổi sang IP mới, DNS đã cập nhật nhưng nhiều pod .NET vẫn gửi request vào IP cũ suốt nhiều giờ; restart pod thì hết.",
			"options": [
				"HttpClient static giữ connection cũ nên không resolve lại DNS; dùng IHttpClientFactory hoặc PooledConnectionLifetime",
				"Policy Polly của từng pod cache kết quả resolve DNS ngay từ lần gọi đầu nên phải xoá cache policy mỗi khi deploy lại",
				"Kestrel giữ một bảng DNS riêng cho các lời gọi outbound nên cần gọi StopApplication định kỳ để nó được làm mới lại",
				"Biến môi trường ASPNETCORE_URLS trỏ cứng vào IP cũ của load balancer nên phải sửa rồi triển khai lại toàn bộ các pod",
			],
			"answer": 0,
			"why": "Connection TCP giữ mở mãi không bao giờ resolve lại tên miền. Restart pod tạo connection mới nên tạm hết. Handler của IHttpClientFactory (mặc định xoay 2 phút) hoặc SocketsHttpHandler.PooledConnectionLifetime giải quyết việc này.",
			"interview_say": "Không dùng static HttpClient mặc định cho service-to-service qua DNS đổi được; dùng IHttpClientFactory hoặc đặt PooledConnectionLifetime, đồng thời không capture typed client vào Singleton.",
		},
		{
			"id": "tw_loyalty_double",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
			"scenario": "Consumer cộng điểm Loyalty đôi khi cộng hai lần cho cùng một đơn sau khi RabbitMQ mất kết nối giữa chừng, dù code không có lỗi logic.",
			"options": [
				"Broker giao lại vì ack thất lạc; consumer phải idempotent, lưu MessageId cùng transaction với việc cộng điểm",
				"RabbitMQ gửi trùng do bug của broker; nâng cấp lên phiên bản mới để có exactly-once cho mọi queue trong cụm",
				"Consumer chạy nhiều thread song song nên cần bọc `lock` quanh handler để không còn gửi trùng ở cấp cụm máy chủ",
				"Message thiếu routing key nên bị phân tán sang hai queue; đặt `orderId` làm routing key để chỉ vào một queue",
			],
			"answer": 0,
			"why": "Broker phổ biến đảm bảo at-least-once: nếu consumer xử lý xong nhưng ack thất lạc thì message được giao lại. Dedupe phải nằm ở consumer (InboxState/unique MessageId) và chung transaction với thay đổi trạng thái.",
			"interview_say": "At-least-once là mặc định thực tế, nên consumer nào cũng cần idempotent: bảng inbox/unique MessageId hoặc thao tác tự idempotent (set thay vì cộng dồn).",
		},
		{
			"id": "tw_saga_stuck",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
			"scenario": "Hàng nghìn đơn kẹt ở trạng thái AwaitingPayment sau khi Payment Service chết 20 phút; khi service sống lại vẫn không ai xử lý những đơn đó.",
			"options": [
				"Saga thiếu timeout: thêm bước hẹn giờ để quá hạn thì chạy bù trừ huỷ đơn hoặc truy vấn lại trạng thái thanh toán",
				"Tăng TTL của queue Payment lên vài ngày để message luôn chờ cho tới khi Payment Service hoạt động lại",
				"Chạy cron mỗi đêm `UPDATE Orders SET Status = 'Cancelled'` cho mọi đơn quá 1 giờ, bất kể thanh toán thành công hay chưa",
				"Bật retry vô hạn ở publisher của Order Service cho tới khi nhận được phản hồi từ Payment Service",
			],
			"answer": 0,
			"why": "Một saga không có timeout sẽ chờ vô hạn một sự kiện không bao giờ đến. Cần deadline (ví dụ Schedule trong MassTransit state machine) và nhánh bù trừ hoặc đối soát trạng thái thực tế trước khi huỷ.",
			"interview_say": "Mọi bước chờ trong saga cần timeout + hành động bù trừ; trước khi huỷ phải hỏi lại Payment để tránh huỷ đơn đã trả tiền, và có alert cho saga quá hạn.",
		},
		{
			"id": "tw_oversell_pods",
			"topic": "Locking, Oversell & Idempotency",
			"scenario": "Flash sale: code trừ kho dùng `lock(_gate)`, test local đúng, nhưng lên production 6 pod vẫn bán lố 40 sản phẩm.",
			"options": [
				"Lock trong process chỉ khoá được từng pod; đẩy điều kiện xuống DB: `UPDATE ... WHERE Stock >= qty` hoặc RowVersion",
				"6 pod dùng chung một SemaphoreSlim vì cùng một image; nâng lên Mutex có tên để khoá liên tiến trình giữa các pod",
				"Thiếu `AsNoTracking()` khi đọc Stock nên ChangeTracker giữ giá trị cũ giữa các request; thêm AsNoTracking là đủ",
				"Isolation ReadCommitted quá yếu; đổi cả hệ thống sang Serializable là xong, không cần xử lý thêm lỗi 40001 hay retry",
			],
			"answer": 0,
			"why": "lock/SemaphoreSlim chỉ loại trừ các thread trong cùng một process. Muốn đúng xuyên pod phải nhờ DB: câu UPDATE có điều kiện atomic, hoặc optimistic concurrency kèm xử lý xung đột.",
			"interview_say": "Lock trong bộ nhớ không phải là cơ chế đồng bộ giữa các pod; đẩy bất biến 'Stock >= 0' xuống DB và kiểm tra affectedRows.",
		},
		{
			"id": "tw_deadlock_40p01",
			"topic": "Locking, Oversell & Idempotency",
			"scenario": "Log production xuất hiện `40P01 deadlock detected` vài lần mỗi giờ ở API chuyển tiền sau khi thêm tính năng chuyển nhiều tài khoản trong một request.",
			"options": [
				"Các transaction khoá nhiều dòng ngược thứ tự; sắp theo Id tăng dần và retry có giới hạn khi gặp 40P01",
				"Connection pool quá nhỏ khiến transaction chờ nhau; tăng `Maximum Pool Size` gấp đôi sẽ loại bỏ hẳn deadlock",
				"Lỗi nằm ở driver Npgsql chọn nhầm nạn nhân deadlock; nâng version Npgsql và bật Multiplexing là hết lỗi",
				"`CommandTimeout` quá ngắn cắt ngang UPDATE; tăng lên 120 giây để các transaction đợi nhau xong việc",
			],
			"answer": 0,
			"why": "Deadlock là vòng chờ: T1 giữ A chờ B, T2 giữ B chờ A. Phá vòng bằng thứ tự khoá nhất quán, giữ transaction ngắn, và vẫn retry khi DB chọn nạn nhân.",
			"interview_say": "Triệt Circular Wait bằng lock ordering (sort Id), rút ngắn transaction, và coi 40P01 (Postgres)/1205 (SQL Server) là lỗi tạm thời có thể retry.",
		},
		{
			"id": "tw_cache_nolimit",
			"topic": "Memory, GC & Performance",
			"scenario": "Pod bị OOMKilled mỗi vài giờ. gcdump cho thấy IMemoryCache chứa hàng triệu entry, mà key chứa cả chuỗi tìm kiếm người dùng gõ vào.",
			"options": [
				"Cache không giới hạn với key có cardinality cao; đặt SizeLimit + Size cho từng entry, TTL và chuẩn hoá key",
				"GC Gen 0 không dọn kịp; gọi `GC.Collect()` định kỳ bằng BackgroundService sẽ giải phóng các entry còn đang được cache tham chiếu",
				"Các entry bị phân mảnh trong LOH; chuyển sang Server GC là đủ để cache tự thu nhỏ lại",
				"IMemoryCache tự xoá entry khi pod gần hết RAM, nên chỉ cần tăng memory limit của pod là xong",
			],
			"answer": 0,
			"why": "IMemoryCache không tự loại bỏ entry theo áp lực bộ nhớ của tiến trình; nếu không có SizeLimit/TTL, mọi key mới (như query tìm kiếm) làm cache phình mãi. GC không thu entry còn được tham chiếu.",
			"interview_say": "Cache luôn phải có giới hạn: SizeLimit và Size từng entry, TTL, key chuẩn hoá; theo dõi hit-rate và số entry bằng metrics.",
		},
		{
			"id": "tw_worker_stophost",
			"topic": "Async, Threading & Concurrency",
			"scenario": "Sau khi nâng từ .NET 5 lên .NET 8, pod Worker restart liên tục với log 'BackgroundService failed' sau lần lỗi mạng đầu tiên; trước đây lỗi chỉ được log và Worker vẫn chạy.",
			"options": [
				"Từ .NET 6, exception chưa bắt trong ExecuteAsync làm host dừng; bọc vòng lặp bằng try/catch + log + backoff",
				"Bản .NET mới giới hạn số lần retry của HttpClient nên Worker thoát; tăng MaxRetryAttempts của Polly",
				"Liveness probe /healthz gọi quá dày làm Kubernetes restart; tăng `periodSeconds` thì Worker sẽ không bị khởi động lại",
				"Chuyển Worker sang IHostedService thuần thay cho BackgroundService, khi đó exception luôn bị host nuốt im lặng",
			],
			"answer": 0,
			"why": "Từ .NET 6 hành vi mặc định BackgroundServiceExceptionBehavior là StopHost: unhandled exception trong ExecuteAsync làm host dừng. Trước đó lỗi bị nuốt, Worker chết im lặng.",
			"interview_say": "Vòng lặp nền phải tự bắt exception theo từng lượt, log kèm backoff; để lọt exception chỉ khi lỗi không thể phục hồi và bạn muốn pod restart.",
		},
		{
			"id": "tw_migration_rename",
			"topic": "EF Core & Data Access",
			"scenario": "Rolling update 5 pod: migration đổi tên cột `Name` thành `FullName` chạy ở pod đầu tiên, ngay sau đó các pod cũ trả 500 `column Name does not exist`.",
			"options": [
				"Migration phá tương thích bản đang chạy; dùng expand/contract: thêm cột mới, ghi cả hai, rồi xoá cột cũ ở lần deploy sau",
				"Pod đầu tiên giữ lock bảng `__EFMigrationsHistory` quá lâu nên các pod khác lỗi; tăng `CommandTimeout` của migration là hết lỗi",
				"Rolling update không thể áp dụng cho ứng dụng có EF Core; phải tắt cả 5 pod, chạy migration rồi mới bật lại từng pod",
				"Thay `Migrate()` bằng `EnsureCreated()` để EF tự đồng bộ schema theo model mới mà không cần theo dõi từng migration",
			],
			"answer": 0,
			"why": "Trong rolling deploy có lúc hai phiên bản code cùng chạy trên một schema nên thay đổi schema phải tương thích ngược. EnsureCreated không cập nhật DB đã có.",
			"interview_say": "Migration chạy như bước riêng (job/bundle), theo expand/contract; đổi tên cột là hai lần deploy, không phải một.",
		},
		{
			"id": "tw_metric_cardinality",
			"topic": "Resilience & Observability",
			"scenario": "Sau khi thêm metric `http_requests` với label `userId` và URL đầy đủ, backend metrics OOM và dashboard chậm hẳn.",
			"options": [
				"Label cardinality cao sinh số time-series gần như vô hạn; chỉ dùng route template, method, status, đưa userId sang trace/log",
				"Collector thiếu CPU; giảm khoảng scrape xuống 1 giây sẽ gom dữ liệu hiệu quả hơn và giảm tải cho backend metrics",
				"Kiểu Counter không hợp cho request; đổi sang Gauge sẽ giảm số lượng series xuống còn một nửa so với hiện tại",
				"Cần tạo `new Meter(...)` mới cho mỗi request để series cũ tự bị xoá khỏi collector sau khi request kết thúc",
			],
			"answer": 0,
			"why": "Mỗi tổ hợp giá trị label tạo một time-series riêng. userId/URL đầy đủ không giới hạn nên bộ nhớ của backend tăng vô hạn.",
			"interview_say": "Metric chỉ dùng label có tập giá trị nhỏ và biết trước (route template, status); dữ liệu cardinality cao thuộc về trace/log.",
		},
		{
			"id": "tw_forwarded_headers",
			"topic": "ASP.NET Core Pipeline & Config",
			"scenario": "Đặt app sau ingress NGINX trong Kubernetes: `Request.Scheme` luôn là http, link sinh ra là http, và `UseHttpsRedirection` gây vòng redirect vô hạn.",
			"options": [
				"Ingress kết thúc TLS rồi gọi pod bằng HTTP nên app thấy http; bật `UseForwardedHeaders` (X-Forwarded-Proto) ở đầu pipeline",
				"Chứng chỉ TLS của pod hết hạn nên redirect lặp; cấp lại chứng chỉ và đặt `UseHsts()` trước `UseHttpsRedirection()`",
				"Kestrel không hỗ trợ chạy sau reverse proxy; phải mở cổng 443 trực tiếp trên mọi pod và bỏ hẳn ingress đi",
				"`UseHttpsRedirection` chỉ chạy được ở môi trường Development nên cần bỏ nó khỏi Program.cs và redirect ở tầng CDN",
			],
			"answer": 0,
			"why": "Khi proxy kết thúc TLS, app chỉ thấy kết nối HTTP. Forwarded Headers Middleware đọc X-Forwarded-Proto/For để khôi phục scheme và IP gốc (chỉ tin proxy đã khai báo).",
			"interview_say": "Sau reverse proxy cần UseForwardedHeaders ở đầu pipeline, cấu hình KnownProxies/KnownNetworks; ảnh hưởng cả redirect, link tuyệt đối, rate limit theo IP.",
		},
		{
			"id": "tw_options_snapshot",
			"topic": "DI, Lifetimes & Design",
			"scenario": "Dev inject IOptionsSnapshot<FeatureOptions> vào service Singleton: ở Development báo 'Cannot consume scoped service', còn production chạy được nhưng sửa ConfigMap thì giá trị không bao giờ đổi.",
			"options": [
				"IOptionsSnapshot là Scoped nên Singleton giữ mãi giá trị đầu (captive); dùng IOptionsMonitor<T> cho config reload nóng",
				"IOptionsSnapshot chỉ hỗ trợ appsettings.json, không đọc biến môi trường hay ConfigMap; chuyển hết cấu hình vào file JSON",
				"Phải gọi `services.Configure<FeatureOptions>()` thêm lần thứ hai ở Production để bật `reloadOnChange` cho Singleton",
				"Đổi service sang Transient là đủ, khi đó `IOptions<T>` sẽ tự reload mỗi lần được inject vào service mới",
			],
			"answer": 0,
			"why": "ValidateScopes chỉ bật mặc định ở Development nên production không báo lỗi, nhưng snapshot bị resolve từ root scope và sống mãi như Singleton. IOptions<T> không bao giờ reload; IOptionsMonitor<T> mới có CurrentValue/OnChange.",
			"interview_say": "Singleton/Worker cần config nóng thì dùng IOptionsMonitor<T>; IOptionsSnapshot chỉ dành cho Scoped; bật ValidateScopes/ValidateOnBuild cả ở CI.",
		},
	],
	"deeps": [
		{
			"id": "dnd1",
			"topic": "Memory, GC & Performance",
			"level": "adv",
			"title": "Case Study: API p99 tăng dần dưới tải, do HttpClient, sync-over-async và rác trên hot path",
			"sections": [
				("1. Bối cảnh và triệu chứng (số liệu minh hoạ)", "Endpoint `GET /orders/{id}` gọi thêm Payment API rồi trả JSON. Ở tải vừa phải, p99 ban đầu thấp; sau khoảng 10 phút dưới tải đều, p99 tăng dần lên hàng giây, CPU pod chỉ ở mức thấp, log xuất hiện `SocketException` (không cấp được địa chỉ/cổng) vào giờ cao điểm, RAM tăng chậm và Gen 2 GC xuất hiện đều đặn. Các con số trong bài là ví dụ minh hoạ để chọn hướng chẩn đoán, không phải kết quả đo thật."),
				("2. Chẩn đoán: đọc gì, lệnh nào", "Mỗi triệu chứng ứng với một công cụ, đo trước rồi mới sửa. `dotnet-counters monitor -p <PID> System.Runtime` xem threadpool-queue-length, threadpool-thread-count, alloc-rate, gen-2-gc-count, loh-size. Trong container đếm socket ở TIME_WAIT bằng `ss -s` (hoặc `netstat -an` lọc TIME_WAIT) để kiểm tra giả thuyết cạn port. `dotnet-stack report -p <PID>` hoặc `dotnet-trace` tìm các thread đang kẹt ở `.GetAwaiter().GetResult()`. Bật logging EF Core để đếm số câu SQL và xem câu có nhiều JOIN. Kết quả đọc được quyết định thứ tự sửa, không đoán."),
				("3. Nguyên nhân gốc (cơ chế)", "Có bốn nguyên nhân chồng lên nhau. (a) `new HttpClient()` mỗi request: sau Dispose, socket nằm ở TIME_WAIT nhiều phút nên cạn ephemeral port. (b) Một hàm helper gọi `.GetAwaiter().GetResult()` chặn thread ThreadPool trong khi continuation của chính Task đó cần thread, nên hàng đợi ThreadPool tăng và ThreadPool chỉ nhả thêm thread rất chậm. (c) `Include` nhiều collection kèm tracking mặc định nhân số dòng (Cartesian Explosion) và giữ snapshot trong ChangeTracker. (d) Hot path dùng Split/Substring và `new byte[]` lớn; mảng từ 85.000 byte trở lên vào LOH, chỉ thu hồi cùng Gen 2 nên Gen 2 GC xuất hiện dày."),
				("4. Phương án A/B/C và trade-off", "A: tăng số pod. Nhanh, nhưng chỉ che triệu chứng: mỗi pod vẫn cạn port và kẹt thread theo cùng cơ chế, chi phí hạ tầng tăng. B: sửa từng điểm nóng theo số đo, mỗi thay đổi một PR nhỏ. Chậm hơn A nhưng đúng gốc và đo được từng bước. C: viết lại sang Dapper/Native AOT cho cả service. Lợi ích lớn về cold-start và bộ nhớ nhưng rủi ro cao, mất tính năng EF và tốn thời gian khi chưa chứng minh được đó là nút thắt. Chọn B, giữ A như biện pháp tạm thời nếu đang có sự cố."),
				("5. Cách làm được chọn và vì sao", "Thứ tự theo mức ảnh hưởng đo được: (1) chuyển sang typed client qua `IHttpClientFactory` kèm `AddStandardResilienceHandler()` (gói Microsoft.Extensions.Http.Resilience) để có timeout, retry, circuit breaker và tái sử dụng connection; (2) bỏ mọi `.GetAwaiter().GetResult()`, async xuyên suốt và truyền `CancellationToken`; (3) truy vấn đọc dùng `AsNoTracking()` + `Select` sang DTO, `AsSplitQuery()` khi buộc Include; (4) hot path dùng `ReadOnlySpan<char>`, `ArrayPool<byte>.Shared`, `[LoggerMessage]` và một `JsonSerializerOptions` dùng lại. Vì sao: mỗi bước nhắm đúng một chỉ số trong bước chẩn đoán nên kiểm chứng được."),
				("6. Rollout, rollback và đo lại", "Triển khai canary cho một phần nhỏ pod, so sánh với baseline cùng khung giờ: p99, tỉ lệ lỗi, threadpool-queue-length, số socket TIME_WAIT, gen-2-gc-count và alloc-rate. Giữ cờ cấu hình cho đường truy vấn mới để tắt nhanh nếu kết quả khác. Rollback bằng cách trả về image cũ; vì thay đổi là nhiều PR nhỏ nên có thể lùi từng bước. Tiêu chí hoàn tất: hàng đợi ThreadPool về gần 0, TIME_WAIT ổn định, Gen 2 giảm rõ rệt và p99 không còn tăng theo thời gian chạy."),
				("7. Bài học và bẫy khi phỏng vấn", "Bẫy 1: nói ngay 'dùng Span<T>' hay 'viết lại bằng Dapper' mà chưa đo. Bẫy 2: nhầm async làm một phép tính nhanh hơn; async chỉ giúp throughput của I/O. Bẫy 3: tăng `ThreadPool.SetMinThreads` như thể là cách chữa, trong khi gốc là chặn thread. Điểm cộng: trình bày được quy trình đo (counters, stack/trace, gcdump), nêu cơ chế vật lý của từng nút thắt và nói rõ đo lại sau mỗi thay đổi. Luôn gắn con số với nguồn: số trong bài chỉ là minh hoạ."),
			],
			"diagram": "Request -> [Handler]\n |- new HttpClient   -> TIME_WAIT tăng, cạn port\n |- GetResult()      -> thread kẹt, queue tăng\n |- Include x4+track -> nhân dòng, RAM\n '- new byte[100k]   -> LOH -> Gen2 GC\nQuy trình: counters -> stack/trace -> sửa 1 điểm\n           -> canary -> đo lại với baseline",
			"code": "builder.Services.AddHttpClient<PaymentClient>(c =>\n\t\tc.BaseAddress = new Uri(cfg[\"Payment:Url\"]!))\n\t.AddStandardResilienceHandler();\n\napp.MapGet(\"/orders/{id:long}\", async (long id, AppDbContext db, CancellationToken ct) =>\n{\n\tvar dto = await db.Orders.AsNoTracking()\n\t\t.Where(o => o.Id == id)\n\t\t.Select(o => new OrderDto(o.Id, o.Status, o.Items.Count))\n\t\t.FirstOrDefaultAsync(ct);\n\treturn dto is null ? Results.NotFound() : Results.Ok(dto);\n});",
			"qa_q": "Service đang starvation, bạn có tăng ThreadPool.SetMinThreads để chữa không?",
			"qa_a": "Chỉ như giảm đau tạm thời để qua sự cố: SetMinThreads cho ThreadPool tạo thread sớm hơn nhưng mỗi thread tốn bộ nhớ stack và tăng context switching, và nó không loại bỏ nguyên nhân là code chặn thread. Cách chữa thật là tìm và bỏ sync-over-async bằng dotnet-stack/dotnet-trace, async xuyên suốt với CancellationToken. Sau đó kiểm chứng bằng threadpool-queue-length trở về gần 0 ở cùng mức tải và so sánh với baseline.",
		},
	],
	"quizzes": [
		{
			"id": "dnq1",
			"topic": "DI, Lifetimes & Design",
			"q": "Điều gì xảy ra nếu inject một Scoped service (như DbContext) trực tiếp vào constructor của Singleton?",
			"options": [
				"Captive Dependency: instance Scoped đầu tiên bị Singleton giữ suốt đời app, dùng chung cho mọi request",
				"Container tạo DbContext mới mỗi lần Singleton được gọi nên mọi request vẫn có Unit of Work riêng",
				"CLR tự hạ Singleton xuống Transient khi phát hiện nó phụ thuộc service có vòng đời ngắn hơn",
				"Không có hậu quả gì: Scoped chỉ là gợi ý của container nên các service vẫn thread-safe khi dùng chung giữa nhiều request",
			],
			"answer": 0,
			"explain": "Singleton chỉ được khởi tạo 1 lần nên nó giữ chặt instance Scoped đầu tiên mãi mãi (DbContext không thread-safe, ChangeTracker phình dần). Hãy inject IServiceScopeFactory rồi tạo scope cho từng lượt xử lý.",
		},
		{
			"id": "dnq2",
			"topic": "EF Core & Data Access",
			"q": "Khi nào nên dùng `AsNoTracking()` trong EF Core?",
			"options": [
				"Khi truy vấn chỉ để đọc/hiển thị và không có ý định sửa rồi SaveChanges trên chính các entity đó",
				"Khi cần sửa entity vừa đọc rồi gọi SaveChanges, để EF khỏi tạo snapshot thừa cho thao tác ghi",
				"Khi muốn EF tự thêm `WITH (NOLOCK)` hoặc READ UNCOMMITTED vào SQL để đọc nhanh hơn, không chờ lock",
				"Khi truy vấn có nhiều `Include`, vì AsNoTracking tự tách thành nhiều câu SELECT để tránh Cartesian Explosion",
			],
			"answer": 0,
			"explain": "AsNoTracking() bỏ qua bước lưu snapshot vào ChangeTracker nên nhanh hơn, tốn ít RAM hơn. Nó không đổi isolation level và không tự tách truy vấn (đó là việc của AsSplitQuery).",
		},
		{
			"id": "dnq3",
			"topic": "Resilience & Observability",
			"q": "Vì sao không nên tạo `new HttpClient()` cho mỗi HTTP request trong .NET?",
			"options": [
				"Mỗi instance có pool connection riêng; sau Dispose socket nằm ở TIME_WAIT nhiều phút nên cạn ephemeral port",
				"HttpClient không thread-safe nên hai request đồng thời trên cùng một instance sẽ ghi đè header của nhau",
				"Mỗi `new HttpClient()` buộc làm lại toàn bộ bước xác thực chứng chỉ TLS nên chậm hơn rõ rệt",
				"HttpClient chỉ hợp lệ khi tạo trong static constructor, còn dùng toán tử new sẽ ném InvalidOperationException",
			],
			"answer": 0,
			"explain": "Mỗi instance tạo handler/socket pool riêng; đóng xong OS vẫn giữ TIME_WAIT nhiều phút. HttpClient là thread-safe để dùng chung; hãy dùng IHttpClientFactory để vừa tái sử dụng connection vừa xoay DNS.",
		},
		{
			"id": "dnq4",
			"topic": "Memory, GC & Performance",
			"q": "Trong .NET GC, một object có kích thước >= 85.000 bytes sẽ được đưa vào vùng nào?",
			"options": [
				"LOH (Large Object Heap), thu hồi cùng Gen 2 và mặc định không bị compact nên dễ phân mảnh",
				"Gen 0 nhưng bị đánh dấu pinned, vì object lớn không được phép dịch chuyển khi GC compact",
				"Stack của thread hiện tại, nên mảng lớn được giải phóng ngay khi phương thức tạo ra nó kết thúc",
				"Pinned Object Heap (POH), vùng riêng cho mọi mảng vượt ngưỡng và không bao giờ bị thu hồi",
			],
			"answer": 0,
			"explain": "Large Object Heap ít được compact hơn Gen 0/1 và chỉ thu hồi khi Gen 2 GC, nên tạo mảng lớn liên tục dễ gây phân mảnh. Dùng ArrayPool<T> để tái sử dụng buffer.",
		},
		{
			"id": "dnq5",
			"topic": "Async, Threading & Concurrency",
			"q": "Từ khoá `await` trong C# thực chất làm gì khi gọi I/O (như gọi DB)?",
			"options": [
				"Trả thread hiện tại về ThreadPool; khi I/O xong, một thread rảnh nhận continuation chạy tiếp",
				"Tạo ngay một OS thread riêng cho lời gọi I/O để request không bị chặn, rồi huỷ thread khi xong",
				"Giữ nguyên thread nhưng hạ độ ưu tiên xuống để các request khác được lập lịch chạy trước",
				"Chạy phần code phía sau song song ngay lập tức với I/O nên kết quả có thể chưa sẵn sàng khi dùng",
			],
			"answer": 0,
			"explain": "Async I/O không tạo thread mới mà trả thread về pool nhờ IOCP/epoll, giúp ít thread phục vụ hàng nghìn kết nối đồng thời.",
		},
		{
			"id": "dnq6",
			"topic": "ASP.NET Core Pipeline & Config",
			"q": "Trong ASP.NET Core, thứ tự chuẩn của bộ 3 middleware Routing/Authentication/Authorization là gì?",
			"options": [
				"UseRouting -> UseAuthentication -> UseAuthorization, với UseExceptionHandler đặt ở đầu chuỗi",
				"UseAuthorization -> UseAuthentication -> UseRouting, vì phân quyền cần quyết định trước khi tìm endpoint",
				"UseRouting -> UseAuthorization -> UseAuthentication, để loại sớm request không đủ quyền rồi mới dựng danh tính",
				"UseCors -> UseAuthorization -> UseAuthentication, để CORS preflight không bị chặn bởi bước xác thực",
			],
			"answer": 0,
			"explain": "Routing xác định endpoint, Authentication dựng danh tính User, Authorization mới kiểm tra quyền dựa trên User và metadata của endpoint. Đảo Authorization lên trước Authentication là lỗi kinh điển.",
		},
		{
			"id": "dnq7",
			"topic": "ASP.NET Core Pipeline & Config",
			"q": "Muốn Global Exception Handling chuẩn .NET 8+ trả về ProblemDetails (RFC 9457), ta dùng cơ chế nào?",
			"options": [
				"IExceptionHandler đăng ký qua AddExceptionHandler<T>(), kèm AddProblemDetails() và UseExceptionHandler()",
				"IActionFilter đăng ký toàn cục trong MvcOptions.Filters, vì filter bắt được cả lỗi xảy ra ở middleware",
				"IHostedService chạy ở đầu pipeline, được host gọi mỗi khi có exception chưa xử lý trong request",
				"IMiddleware bọc try/catch riêng cho từng endpoint, vì .NET 8 không có cơ chế xử lý lỗi toàn cục",
			],
			"answer": 0,
			"explain": "IExceptionHandler.TryHandleAsync() chạy trong middleware UseExceptionHandler ở đầu pipeline nên bắt được mọi unhandled exception. Action filter chỉ thấy lỗi bên trong MVC, không thấy lỗi ở middleware.",
		},
		{
			"id": "dnq8",
			"topic": "Memory, GC & Performance",
			"q": "Công cụ nào của .NET CLI dùng để chụp đồ thị heap tìm Memory Leak nhẹ nhất trên production?",
			"options": [
				"dotnet-gcdump collect: chụp đồ thị object/GC root nhẹ, không cần dump toàn bộ bộ nhớ tiến trình",
				"dotnet-dump collect --type Full: chụp toàn bộ bộ nhớ vì đồ thị tham chiếu một mình thì không đủ tìm leak",
				"dotnet-counters collect: bộ đếm gen-2-gc-count đã chỉ thẳng ra class nào đang giữ tham chiếu",
				"dotnet-trace collect --profile cpu-sampling: leak thể hiện qua thời gian CPU mà từng hàm tiêu tốn",
			],
			"answer": 0,
			"explain": "dotnet-gcdump tạo file nhỏ chỉ chứa đồ thị tham chiếu (GC Roots) nên ít làm treo app hơn full dump. dotnet-counters chỉ cho biết có tăng hay không, không chỉ ra ai giữ tham chiếu.",
		},
		{
			"id": "qz_async_using",
			"topic": "Async, Threading & Concurrency",
			"q": "Phương thức tạo `using var scope = ...; var db = ...;` rồi `return db.Orders.ToListAsync(ct);` (không await). Lỗi gì xảy ra?",
			"options": [
				"Scope và DbContext bị Dispose ngay khi hàm return, lúc Task chưa xong: ném ObjectDisposedException",
				"Task chạy trên thread mới nên kết quả trả về rỗng vì DbContext của thread gọi chưa kịp khởi tạo xong",
				"Compiler cảnh báo CS4014 và tự thêm await hộ, nên hành vi vẫn đúng như khi viết `return await`",
				"Truy vấn bị chạy đồng bộ vì thiếu từ khoá async, dẫn tới block thread của request tới khi ToList xong",
			],
			"answer": 0,
			"explain": "Không await thì `using` kết thúc ngay khi hàm trả về Task chưa hoàn tất, scope và DbContext bị Dispose giữa chừng. Trong phương thức có `using`/`try`, luôn `return await`.",
		},
		{
			"id": "qz_whenall_dbctx",
			"topic": "Async, Threading & Concurrency",
			"q": "Chạy `Task.WhenAll(ids.Select(id => db.Orders.FindAsync(id).AsTask()))` trên cùng một DbContext gây ra điều gì?",
			"options": [
				"Lỗi 'second operation was started on this context' vì DbContext không thread-safe; dùng truy vấn `Contains`",
				"Không lỗi, EF Core tự tuần tự hoá các lời gọi song song bằng lock nội bộ trên ChangeTracker nên kết quả vẫn đúng",
				"Deadlock giữa các Task vì mọi nhánh cùng giữ một connection; chỉ cần tăng `Maximum Pool Size` để thoát",
				"Chạy đúng nhưng chậm, vì WhenAll luôn dồn các Task về một thread của SynchronizationContext",
			],
			"answer": 0,
			"explain": "DbContext chỉ cho một thao tác tại một thời điểm. Muốn song song phải dùng DbContext riêng cho từng nhánh (IDbContextFactory) hoặc tốt hơn là gộp thành một truy vấn `Where(o => ids.Contains(o.Id))`.",
		},
		{
			"id": "qz_jsonoptions",
			"topic": "Memory, GC & Performance",
			"q": "Vì sao tạo `new JsonSerializerOptions()` bên trong mỗi lần gọi Serialize là lỗi hiệu năng?",
			"options": [
				"Mỗi instance tự dựng lại cache metadata/serializer cho từng kiểu, tốn CPU và RAM; nên tạo một lần rồi dùng lại",
				"Options chỉ được phép có một instance cho mỗi process, instance thứ hai làm Serialize ném exception",
				"Instance mới luôn bật indent và camelCase mặc định nên chuỗi JSON dài hơn khi gửi qua mạng",
				"Mỗi instance tạo thêm một thread riêng trong ThreadPool để serialize, làm tăng số thread không cần thiết khi tải cao",
			],
			"answer": 0,
			"explain": "System.Text.Json cache thông tin kiểu theo từng JsonSerializerOptions. Tạo mới mỗi lần làm mất cache và phát sinh cấp phát lặp lại; hãy giữ một instance static/readonly (hoặc dùng source generator).",
		},
		{
			"id": "qz_arraypool_return",
			"topic": "Memory, GC & Performance",
			"q": "Quên gọi `ArrayPool<byte>.Shared.Return(buf)` sau khi `Rent` thì hậu quả là gì?",
			"options": [
				"Không rò rỉ: mảng vẫn được GC thu như thường, nhưng pool mất tác dụng và vẫn phát sinh cấp phát mới",
				"Mảng bị giữ mãi trong pool và phình bộ nhớ theo từng request cho tới khi tiến trình khởi động lại hoàn toàn",
				"Lần Rent kế tiếp ném InvalidOperationException vì pool phát hiện còn mảng chưa được trả lại từ lần trước",
				"Mảng bị GC thu hồi ngay, kể cả khi code còn đang đọc ghi, vì pool đã đánh dấu nó là vô chủ",
			],
			"answer": 0,
			"explain": "Pool chỉ giữ tham chiếu tới các mảng đã Return. Mảng không được trả sẽ như mảng thường: GC thu khi hết tham chiếu. Mất lợi ích tái sử dụng chứ không phải leak vô hạn.",
		},
		{
			"id": "qz_config_precedence",
			"topic": "ASP.NET Core Pipeline & Config",
			"q": "Khoá `Jwt:Issuer` có trong appsettings.json, appsettings.Production.json và biến môi trường `Jwt__Issuer` của pod. Giá trị nào thắng theo cấu hình mặc định của WebApplication.CreateBuilder?",
			"options": [
				"Biến môi trường `Jwt__Issuer`, vì nó được nạp sau các file appsettings và ghi đè giá trị trước đó",
				"appsettings.json gốc, vì file không gắn tên môi trường luôn có độ ưu tiên cao nhất theo mặc định",
				"appsettings.Production.json, vì file theo môi trường thắng mọi nguồn khác kể cả biến môi trường",
				"Giá trị khai báo đầu tiên trong Program.cs, vì Configuration không cho phép ghi đè khoá đã bind",
			],
			"answer": 0,
			"explain": "Nguồn nạp sau thắng: appsettings.json < appsettings.{Environment}.json < user secrets (Development) < biến môi trường < tham số dòng lệnh. Dấu `__` trong tên biến môi trường tương ứng với `:`.",
		},
		{
			"id": "qz_di_fire_forget",
			"topic": "DI, Lifetimes & Design",
			"q": "Controller viết `_ = Task.Run(() => emailSvc.SendAsync(order));` trong đó emailSvc dùng DbContext Scoped. Rủi ro lớn nhất?",
			"options": [
				"Request kết thúc làm scope bị Dispose khi tác vụ nền còn chạy: ObjectDisposedException hoặc mất việc khi pod tắt",
				"Task.Run luôn chạy đồng bộ trên thread của request nên mọi lợi ích của fire-and-forget biến mất",
				"DI container tự tạo scope mới cho Task.Run, nên DbContext được nhân bản và ghi dữ liệu hai lần",
				"Compiler từ chối biên dịch dấu gạch dưới `_ =` khi vế phải là Task trong phương thức controller không khai báo async",
			],
			"answer": 0,
			"explain": "Tác vụ nền chạy ngoài vòng đời request nên scope của request đã bị Dispose. Việc cần chạy nền nên đẩy vào hàng đợi (Channel + BackgroundService hoặc broker) và tạo scope riêng cho từng job.",
		},
		{
			"id": "qz_typed_client_singleton",
			"topic": "DI, Lifetimes & Design",
			"q": "Vì sao không nên giữ typed client (`AddHttpClient<PaymentClient>`) trong một Singleton?",
			"options": [
				"Typed client là Transient; Singleton giữ nó mãi sẽ giữ handler cũ quá vòng xoay 2 phút nên mất refresh DNS",
				"Typed client bắt buộc là Scoped nên Singleton giữ nó sẽ làm ValidateOnStart ném InvalidOperationException ngay lúc khởi động",
				"HttpClient trong typed client bị đóng sau mỗi lần gọi nên Singleton chỉ dùng được cho đúng một request đầu tiên",
				"Typed client tự gắn thêm Polly mỗi lần gọi, nên nếu giữ trong Singleton thì các policy bị chạy lặp nhân đôi lên",
			],
			"answer": 0,
			"explain": "Tài liệu IHttpClientFactory khuyến nghị typed client là Transient/Scoped, không capture vào Singleton vì handler bên trong không được xoay vòng. Trong Singleton, inject IHttpClientFactory rồi CreateClient mỗi lần dùng.",
		},
		{
			"id": "qz_fromsql",
			"topic": "EF Core & Data Access",
			"q": "Cách nào dùng SQL thô trong EF Core 7+ vẫn tham số hoá và tránh SQL injection?",
			"options": [
				"`db.Users.FromSql($\"... WHERE Name = {name}\")`: biến trong chuỗi interpolated được chuyển thành tham số DB",
				"`FromSqlRaw(\"... WHERE Name = '\" + name + \"'\")`, vì FromSqlRaw luôn tự escape dấu nháy đơn trong chuỗi nối",
				"`FromSqlRaw($\"... WHERE Name = {name}\")`, vì tiền tố `$` luôn được EF bắt lại và đổi thành parameter",
				"Gọi `AsNoTracking()` sau FromSql, vì khi tracking tắt thì EF bỏ qua phần SQL do người dùng nhập vào",
			],
			"answer": 0,
			"explain": "FromSql nhận FormattableString nên tách giá trị thành tham số. FromSqlRaw nhận string đã nối sẵn (kể cả khi viết `$\"...\"`) nên chuỗi đã chứa giá trị trước khi EF nhìn thấy: nguy cơ injection.",
		},
		{
			"id": "qz_keyset",
			"topic": "EF Core & Data Access",
			"q": "Trang danh sách 5 triệu dòng dùng `Skip(page * size).Take(size)` chậm dần ở các trang sâu. Cách khắc phục chuẩn?",
			"options": [
				"Keyset pagination: `Where(x => x.Id > lastId)` trên cột có index, `OrderBy` cùng cột, rồi `Take(size)`",
				"Thêm `AsSplitQuery()` để EF chia truy vấn phân trang thành nhiều câu nhỏ chạy nhanh hơn ở trang sâu",
				"Chuyển sang `IEnumerable` để lọc bằng C# sau khi tải từng trang 5 triệu dòng vào RAM của ứng dụng",
				"Tăng `Maximum Pool Size` và `CommandTimeout` vì OFFSET lớn chỉ chậm do thiếu connection chạy song song",
			],
			"answer": 0,
			"explain": "OFFSET buộc DB đọc rồi bỏ qua mọi dòng trước đó nên càng sâu càng chậm. Keyset dùng điều kiện trên cột có index để nhảy thẳng tới vị trí.",
		},
		{
			"id": "qz_outbox_relay",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
			"q": "Worker relay đọc bảng Outbox rồi publish ra broker đảm bảo mức giao message nào cho consumer?",
			"options": [
				"At-least-once: relay có thể publish trùng nếu crash trước khi đánh dấu đã gửi, nên consumer phải idempotent",
				"Exactly-once đầu-cuối, vì bảng Outbox nằm cùng transaction với dữ liệu nghiệp vụ nên không bao giờ trùng",
				"At-most-once: relay xoá dòng Outbox trước khi publish nên có thể mất event nhưng không bao giờ trùng",
				"Không đảm bảo gì cả, Outbox chỉ để ghi nhật ký kiểm toán các event đã được publish thành công",
			],
			"answer": 0,
			"explain": "Outbox giải quyết Dual-Write (ghi DB và publish không cùng nguyên tử) nhưng bước relay vẫn có thể gửi lặp. Vì vậy cần Inbox/idempotency ở consumer.",
		},
		{
			"id": "qz_event_versioning",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
			"q": "Producer cần thêm trường `Currency` vào event `OrderPaid` trong khi các consumer cũ chưa kịp deploy. Cách an toàn nhất?",
			"options": [
				"Thêm trường tuỳ chọn có giá trị mặc định, giữ nguyên tên/kiểu cũ; consumer cũ bỏ qua trường lạ",
				"Đổi tên `Amount` thành `AmountMinor` cùng lúc để buộc mọi consumer phải cập nhật, deploy producer trước",
				"Tạo queue mới cho mọi consumer rồi xoá queue cũ ngay sau khi producer deploy xong để khỏi lẫn phiên bản",
				"Đổi kiểu `Amount` từ decimal sang string trong cùng lần phát hành để chuẩn hoá tiền tệ ở mọi consumer",
			],
			"answer": 0,
			"explain": "Thay đổi tương thích ngược (thêm trường tuỳ chọn) cho phép producer và consumer deploy độc lập. Đổi tên/kiểu hay xoá trường phá vỡ consumer cũ đang còn message trong queue.",
		},
		{
			"id": "qz_kafka_commit",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
			"q": "Consumer Kafka commit offset TRƯỚC khi xử lý xong message rồi pod crash giữa chừng. Hậu quả?",
			"options": [
				"Message có thể bị mất: offset đã nhích qua nên lần restart bắt đầu sau message chưa xử lý (at-most-once)",
				"Message luôn được xử lý lại đúng một lần nhờ cơ chế exactly-once mặc định của consumer group",
				"Broker giữ nguyên message và tự giao lại cho consumer khác trong group sau khi hết session timeout",
				"Consumer group bị khoá vĩnh viễn cho tới khi xoá thủ công topic vì offset vượt quá message chưa xử lý",
			],
			"answer": 0,
			"explain": "Commit sau khi xử lý cho at-least-once (có thể lặp, cần idempotent); commit trước khi xử lý cho at-most-once (có thể mất). Exactly-once cần cơ chế đặc biệt (transaction), không phải mặc định.",
		},
		{
			"id": "qz_percentiles",
			"topic": "Resilience & Observability",
			"q": "Dashboard chỉ hiển thị latency trung bình 120ms nhưng người dùng phàn nàn chậm. Nên xem gì?",
			"options": [
				"Phân vị p95/p99 từ histogram, vì một nhóm nhỏ request rất chậm bị trung bình che mất",
				"Giá trị lớn nhất (max) duy nhất, vì đây là con số bắt buộc để đánh giá SLO của dịch vụ",
				"Tổng số request mỗi giây, vì lượng request giảm luôn đồng nghĩa độ trễ trung bình đang tăng",
				"Mức CPU trung bình của pod, vì CPU thấp chứng minh độ trễ phía người dùng cũng thấp",
			],
			"answer": 0,
			"explain": "Trung bình che giấu đuôi phân phối. Dùng histogram (OpenTelemetry Histogram / System.Diagnostics.Metrics) để xem p95/p99 và đặt SLO theo phân vị.",
		},
		{
			"id": "qz_timeout_budget",
			"topic": "Resilience & Observability",
			"q": "Gateway timeout 5s, Order gọi Payment (timeout 30s), Payment gọi Bank (timeout 30s). Vấn đề của cấu hình này?",
			"options": [
				"Timeout tầng sau dài hơn tầng trước: client bỏ sau 5s mà Payment/Bank vẫn giữ tài nguyên; cần giảm dần + CancellationToken",
				"Không có vấn đề, timeout dài ở tầng sâu giúp giao dịch ngân hàng luôn hoàn tất nên không cần đồng bộ với timeout của Gateway",
				"Timeout của HttpClient chỉ áp dụng cho kết nối đầu tiên nên phải cấu hình lại ở mỗi lần retry của Polly, nếu không sẽ bị bỏ qua",
				"Gateway phải tăng timeout lên bằng tổng các tầng phía sau (60s) thì mọi lỗi 504 mới biến mất hoàn toàn trên production",
			],
			"answer": 0,
			"explain": "Mỗi tầng nên có timeout nhỏ hơn tầng gọi nó và truyền CancellationToken để việc dư thừa dừng khi client đã bỏ. Nếu không, hệ thống làm việc vô ích và giữ connection.",
		},
		{
			"id": "qz_unique_idem",
			"topic": "Locking, Oversell & Idempotency",
			"q": "Cách đơn giản và bền để chặn `POST /payments` bị xử lý trùng theo Idempotency-Key trong DB?",
			"options": [
				"Bảng lưu key có unique index, insert chung transaction với nghiệp vụ; trùng thì bắt lỗi unique và trả response cũ",
				"Kiểm tra `Any(key)` rồi mới insert ở hai câu lệnh riêng, vì thế hai request song song không thể cùng lọt qua được",
				"Lưu key trong `IMemoryCache` của từng pod với TTL 24 giờ, vì cache cục bộ là đủ cho mọi pod của cụm Kubernetes",
				"Dùng `lock(string.Intern(key))` quanh handler, vì chuỗi intern được dùng chung giữa mọi pod trong cùng một cụm",
			],
			"answer": 0,
			"explain": "Chỉ ràng buộc unique của DB mới chặn được race giữa các pod. Check-then-insert tách rời vẫn có khe hở, còn lock/cache cục bộ không có tác dụng xuyên pod.",
		},
		{
			"id": "qz_skip_locked",
			"topic": "Locking, Oversell & Idempotency",
			"q": "Nhiều worker cùng lấy job từ bảng Jobs trong Postgres, mỗi job chỉ được một worker nhận. Câu lệnh phù hợp?",
			"options": [
				"`SELECT ... FOR UPDATE SKIP LOCKED LIMIT n` trong transaction: bỏ qua dòng đang bị worker khác khoá",
				"`SELECT ... WHERE Status = 'Pending'` rồi UPDATE từng dòng, vì ReadCommitted đã tự ngăn hai worker lấy cùng dòng",
				"`SELECT ... FOR UPDATE` thông thường, vì worker khác sẽ tự nhảy qua dòng đang bị khoá mà không chờ",
				"`LOCK TABLE Jobs IN ACCESS EXCLUSIVE MODE` mỗi lần poll để chỉ một worker truy cập bảng tại một thời điểm",
			],
			"answer": 0,
			"explain": "FOR UPDATE thường làm worker sau phải chờ dòng bị khoá; SKIP LOCKED bỏ qua để chạy song song. ACCESS EXCLUSIVE tuần tự hoá toàn bộ và chặn luôn các truy vấn đọc.",
		},
		{
			"id": "qz_optimistic_retry",
			"topic": "Locking, Oversell & Idempotency",
			"q": "Gặp `DbUpdateConcurrencyException` khi cập nhật hồ sơ. Cách xử lý hợp lý nhất?",
			"options": [
				"Reload entity, áp lại thay đổi nghiệp vụ rồi thử lại có giới hạn số lần; hết lượt thì trả 409 Conflict",
				"Bắt exception và ghi đè bằng giá trị phía client (ClientWins) cho mọi entity để người dùng luôn thấy mình thắng",
				"Nâng isolation lên Serializable để exception không bao giờ xảy ra rồi bỏ cột RowVersion khỏi mô hình",
				"Retry vô hạn trong `while(true)` cho tới khi SaveChanges thành công mà không cần reload entity",
			],
			"answer": 0,
			"explain": "Exception cho biết dữ liệu đã bị người khác sửa. Phải đọc lại, quyết định merge/ghi lại, giới hạn retry, và trả 409 khi không thể. Ghi đè mù hoặc retry vô hạn làm mất cập nhật của người khác.",
		},
	],
	"interviews": [
		{
			"id": "iv_captive",
			"topic": "DI, Lifetimes & Design",
			"q": "Giải thích lỗi Captive Dependency trong ASP.NET Core DI và cách xử lý khi một Singleton (ví dụ BackgroundService) cần dùng DbContext?",
			"rubric": [
				("Định nghĩa Captive Dependency (Singleton giữ Scoped)", ["captive dependency", "singleton", "scoped", "vòng đời ngắn", "lifetime"]),
				("Hậu quả: DbContext không thread-safe, dữ liệu cũ, rò rỉ", ["thread-safe", "không thread-safe", "stale", "rò rỉ", "memory leak", "changetracker", "concurrency"]),
				("Cách sửa: tạo scope thủ công hoặc dùng factory", ["iservicescopefactory", "createscope", "createasyncscope", "idbcontextfactory"]),
				("Phát hiện sớm bằng validation của container", ["validatescopes", "validateonbuild", "development", "bắt lỗi sớm"]),
			],
			"model_answer": "Captive Dependency là khi service vòng đời dài (Singleton) giữ tham chiếu tới service vòng đời ngắn (Scoped như DbContext), nên instance Scoped bị giữ sống suốt đời app. Hậu quả: DbContext không thread-safe bị nhiều request dùng chung gây lỗi concurrency, ChangeTracker phình dần và trả dữ liệu cũ. Cách xử lý: Singleton/BackgroundService inject IServiceScopeFactory rồi CreateAsyncScope cho từng job, hoặc dùng IDbContextFactory để tạo DbContext ngắn hạn. Để bắt sớm, bật ValidateScopes và ValidateOnBuild, không chỉ ở Development mà cả trong test/CI.",
		},
		{
			"id": "iv_async_scal",
			"topic": "Async, Threading & Concurrency",
			"q": "Tại sao nói `async/await` giúp tăng khả năng chịu tải (scalability) của Web API chứ không làm một tác vụ CPU nhanh hơn?",
			"rubric": [
				("Trả thread về ThreadPool khi chờ I/O", ["threadpool", "iocp", "epoll", "state machine", "trả thread", "giải phóng thread"]),
				("Phân biệt I/O-bound và CPU-bound", ["i/o-bound", "cpu-bound", "throughput", "task.run", "parallel.foreachasync"]),
				("Tránh sync-over-async gây starvation", [".result", ".wait", "starvation", "sync-over-async", "hill-climbing", "setminthreads"]),
				("Truyền CancellationToken để huỷ việc thừa", ["cancellationtoken", "requestaborted", "huỷ request", "timeout"]),
			],
			"model_answer": "Với tác vụ I/O-bound (DB, HTTP), await biên dịch thành state machine và trả thread hiện tại về ThreadPool trong lúc chờ; khi I/O xong qua IOCP/epoll, một thread rảnh chạy tiếp phần sau await. Nhờ vậy ít thread vẫn phục vụ hàng nghìn request đồng thời, tức tăng throughput. Với CPU-bound, await không làm tính toán nhanh hơn; cần giới hạn song song bằng Parallel.ForEachAsync hoặc đẩy sang worker. Cần tránh .Result/.Wait() vì block thread gây ThreadPool starvation, và luôn truyền CancellationToken (HttpContext.RequestAborted) cùng timeout hợp lý để request bị huỷ không để lại việc thừa ở DB.",
		},
		{
			"id": "iv_pipeline",
			"topic": "ASP.NET Core Pipeline & Config",
			"q": "Trình bày cách thiết kế Middleware Pipeline & Global Exception Handling chuẩn cho một API ASP.NET Core đặt sau reverse proxy?",
			"rubric": [
				("Thứ tự pipeline và vì sao thứ tự quan trọng", ["useexceptionhandler", "userouting", "useauthentication", "useauthorization", "fifo", "thứ tự middleware"]),
				("Short-circuit và convention middleware là Singleton", ["short-circuit", "imiddleware", "invokeasync", "convention middleware", "ratelimiter"]),
				("IExceptionHandler + ProblemDetails + traceId", ["iexceptionhandler", "problemdetails", "traceid", "rfc 9457", "addproblemdetails"]),
				("Reverse proxy: forwarded headers", ["useforwardedheaders", "x-forwarded-proto", "knownproxies", "forwarded headers"]),
			],
			"model_answer": "Pipeline là mô hình ống lồng nhau (FIFO lúc vào, LIFO lúc ra). Đặt UseForwardedHeaders (đọc X-Forwarded-Proto, khai báo KnownProxies) và UseExceptionHandler ở đầu để lấy đúng scheme/IP từ proxy và bắt mọi lỗi, rồi UseRouting, UseCors, UseRateLimiter, UseAuthentication, UseAuthorization, cuối cùng là endpoint. Middleware theo convention là Singleton nên scoped service phải truyền vào InvokeAsync, hoặc dùng IMiddleware đăng ký Scoped; middleware có thể short-circuit để trả 429/401 sớm. Lỗi toàn cục xử lý bằng IExceptionHandler cùng AddProblemDetails() để trả JSON RFC 9457 có traceId, không lộ stack trace.",
		},
		{
			"id": "iv_prod_diag",
			"topic": "Memory, GC & Performance",
			"q": "Service .NET trên production tăng RAM liên tục hoặc treo ThreadPool. Bạn dùng công cụ và quy trình gì để điều tra?",
			"rubric": [
				("Đo realtime bằng dotnet-counters", ["dotnet-counters", "threadpool-queue-length", "gen-2-gc-count", "loh-size", "system.runtime"]),
				("Chụp heap/stack: gcdump, dump, trace, stack", ["dotnet-gcdump", "dotnet-dump", "dotnet-trace", "dotnet-stack", "gc root", "gcroot"]),
				("Các nguyên nhân hay gặp", [".result", "event handler", "static", "cancellationtokensource", "sizelimit", "loh", "arraypool"]),
				("Biện pháp tạm thời và kiểm chứng sau sửa", ["setminthreads", "restart", "memory limit", "so sánh", "baseline"]),
			],
			"model_answer": "Bước 1 là đo: dotnet-counters monitor xem threadpool-queue-length (tăng liên tục nghĩa là starvation do .Result/.Wait()) và gen-2-gc-count, loh-size cho vấn đề bộ nhớ. Bước 2 là chụp bằng chứng: dotnet-stack hoặc dotnet-trace để thấy các thread đang kẹt ở đâu; dotnet-gcdump collect rồi soi GC Root xem event handler không huỷ đăng ký, CancellationTokenSource chưa Dispose, static collection hoặc IMemoryCache thiếu SizeLimit đang giữ object. Giảm đau tạm thời bằng ThreadPool.SetMinThreads hoặc restart theo lịch, sau đó sửa gốc và so sánh baseline bằng cùng bộ counter.",
		},
		{
			"id": "iv_ef_slow_endpoint",
			"topic": "EF Core & Data Access",
			"q": "Endpoint danh sách đơn hàng chậm dần khi dữ liệu tăng và DB CPU cao. Bạn điều tra và tối ưu phía EF Core thế nào?",
			"rubric": [
				("Đo trước: xem SQL thật và query plan", ["tostring", "logto", "explain analyze", "pg_stat_statements", "query plan", "execution plan"]),
				("N+1 và Cartesian Explosion", ["n+1", "include", "asplitquery", "cartesian explosion", "lazy loading", "projection"]),
				("Tracking và projection", ["asnotracking", "select", "dto", "changetracker", "compiled query"]),
				("Phân trang và index", ["keyset", "offset", "skip", "index", "pagination"]),
			],
			"model_answer": "Đầu tiên đo chứ không đoán: bật logging EF (LogTo hoặc OpenTelemetry) để xem số câu SQL và ToQueryString từng truy vấn, rồi EXPLAIN ANALYZE hoặc pg_stat_statements để tìm câu tốn nhất. Hay gặp N+1 do lazy loading hay truy vấn trong vòng lặp, và Cartesian Explosion khi Include nhiều collection; xử lý bằng Select projection sang DTO, AsNoTracking, hoặc AsSplitQuery khi buộc phải Include. Phân trang Skip/Take sâu chậm dần nên chuyển sang keyset pagination trên cột có index, và kiểm tra index phù hợp với WHERE/ORDER BY. Sau cùng đo lại cùng truy vấn để xác nhận cải thiện.",
		},
		{
			"id": "iv_outbox_design",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
			"q": "Thiết kế luồng Order -> Payment/Inventory/Email trong .NET sao cho không mất và không xử lý trùng event khi service crash hoặc broker giao lại?",
			"rubric": [
				("Vấn đề Dual-Write và Outbox cùng transaction", ["dual-write", "outbox", "savechanges", "cùng transaction", "atomic"]),
				("Relay/publisher: MassTransit, CAP, Debezium", ["masstransit", "usebusoutbox", "dotnetcore.cap", "debezium", "relay", "polling"]),
				("Inbox và idempotent consumer", ["inboxstate", "messageid", "idempotent", "at-least-once", "unique"]),
				("Retry, DLQ, ordering", ["dlq", "dead letter", "partition key", "_error", "poison", "maxretry"]),
			],
			"model_answer": "Vấn đề gốc là Dual-Write: ghi DB rồi Publish thì crash giữa hai bước sẽ mất event. Giải pháp là Outbox: ghi event vào bảng Outbox cùng transaction với dữ liệu nghiệp vụ, rồi một relay (MassTransit EF Outbox với UseBusOutbox, DotNetCore.CAP hoặc Debezium CDC) đọc và publish. Vì relay và broker đều là at-least-once nên consumer phải idempotent: lưu MessageId vào bảng InboxState hoặc unique constraint trong cùng transaction. Thêm retry có giới hạn, message lỗi chuyển DLQ kèm alert, và dùng orderId làm partition key khi cần giữ thứ tự theo đơn.",
		},
		{
			"id": "iv_saga_timeout",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
			"q": "Checkout gồm Order, Payment, Inventory, Shipping và Payment có thể chết hoặc chậm. Bạn thiết kế saga như thế nào cho đơn không kẹt vĩnh viễn?",
			"rubric": [
				("Chọn orchestration thay vì choreography khi nhiều bước", ["orchestration", "choreography", "state machine", "masstransit", "temporal"]),
				("Bù trừ cho từng bước đã làm", ["compensating", "bù trừ", "hoàn tiền", "refund", "release stock", "giải phóng tồn kho"]),
				("Timeout / deadline cho bước chờ", ["schedule", "timeout", "deadline", "quá hạn", "hẹn giờ"]),
				("Idempotent, correlation và quan sát", ["correlationid", "idempotent", "trạng thái saga", "alert", "dead letter"]),
			],
			"model_answer": "Với luồng nhiều bước, dùng Saga Orchestration (ví dụ MassTransit state machine hoặc Temporal) để trạng thái và luật rẽ nhánh nằm một chỗ thay vì choreography khó theo dõi. Mỗi bước thành công có hành động bù trừ tương ứng: hoàn tiền, release stock, huỷ vận đơn. Mọi trạng thái chờ phải có timeout: hẹn giờ bằng Schedule, hết hạn thì truy vấn lại trạng thái Payment thực tế rồi mới bù trừ để không huỷ đơn đã trả tiền. Mọi message gắn CorrelationId, handler idempotent, saga quá hạn có alert, và có trạng thái cuối rõ ràng như Completed hoặc Failed.",
		},
		{
			"id": "iv_resilience_downstream",
			"topic": "Resilience & Observability",
			"q": "Dịch vụ Payment bên thứ ba trả 503 và chậm tới 20 giây, API của bạn sập theo. Phân tích nguyên nhân và cách bảo vệ hệ thống?",
			"rubric": [
				("Cô lập: timeout, bulkhead, circuit breaker", ["timeout", "bulkhead", "circuit breaker", "concurrency limiter", "cô lập"]),
				("Retry đúng cách", ["exponential backoff", "jitter", "retry storm", "idempotency-key", "retry"]),
				("Suy giảm có kiểm soát", ["fallback", "degraded", "load shedding", "queue", "cache"]),
				("Quan sát và cảnh báo", ["p99", "histogram", "opentelemetry", "traceid", "slo", "alert"]),
			],
			"model_answer": "Nguyên nhân thường là lời gọi chậm giữ thread và connection, nên lỗi lan dây chuyền (cascading failure). Bảo vệ bằng nhiều lớp: timeout ngắn cho mỗi lần gọi và timeout tổng, bulkhead hoặc concurrency limiter để một downstream chậm không ăn hết tài nguyên, circuit breaker mở khi tỉ lệ lỗi vượt ngưỡng. Retry chỉ cho lỗi tạm thời với exponential backoff cộng jitter, và chỉ với POST có Idempotency-Key để tránh retry storm. Khi breaker mở, trả fallback hoặc đưa job vào queue xử lý sau. Theo dõi p99 bằng histogram, trace có TraceId và alert theo SLO.",
		},
		{
			"id": "iv_oversell",
			"topic": "Locking, Oversell & Idempotency",
			"q": "Flash sale có 50.000 request cạnh tranh 500 sản phẩm. Bạn đảm bảo không bán lố mà vẫn nhanh bằng cách nào?",
			"rubric": [
				("Atomic conditional update ở DB", ["executeupdateasync", "stock >= qty", "affectedrows", "rows == 0", "atomic"]),
				("Optimistic concurrency khi cập nhật phức tạp", ["rowversion", "dbupdateconcurrencyexception", "xmin", "concurrency token", "409 conflict"]),
				("Giảm tranh chấp hot row", ["hot row", "skip locked", "redis", "queue", "channel", "tách shard"]),
				("Idempotency và outbox cho đơn hàng", ["idempotency-key", "unique index", "outbox", "inbox"]),
			],
			"model_answer": "Không dùng đọc-rồi-ghi vì gây Lost Update. Đẩy điều kiện xuống DB bằng UPDATE atomic, ví dụ ExecuteUpdateAsync với WHERE Stock >= qty, rồi kiểm tra affectedRows: bằng 0 nghĩa là hết hàng và trả 409 Conflict. Với cập nhật phức tạp hơn dùng RowVersion hoặc xmin kèm bắt DbUpdateConcurrencyException và retry có giới hạn. Một dòng tồn kho nóng (hot row) sẽ tranh chấp lock, nên có thể tách shard tồn kho, giữ bộ đếm trong Redis hoặc đưa yêu cầu vào queue xử lý tuần tự. Lệnh đặt hàng cần Idempotency-Key với unique index, và dùng Outbox để phát event sau khi giữ chỗ thành công.",
		},
		{
			"id": "iv_k8s_zero_downtime",
			"topic": "Resilience & Observability",
			"q": "Mỗi lần rolling update trên Kubernetes có vài chục lỗi 502. Bạn điều tra và sửa để deploy không gián đoạn như thế nào?",
			"rubric": [
				("Trình tự tắt pod: SIGTERM, preStop, ShutdownTimeout", ["sigterm", "prestop", "shutdowntimeout", "hostoptions", "stoppingtoken", "graceful"]),
				("Readiness khác liveness", ["readiness", "liveness", "readyz", "healthz", "startup probe"]),
				("Drain in-flight request", ["in-flight", "drain", "cancellationtoken", "terminationgraceperiodseconds", "keep-alive"]),
				("Tương thích rollout", ["maxunavailable", "maxsurge", "expand/contract", "tương thích ngược", "migration"]),
			],
			"model_answer": "Khi K8s gửi SIGTERM, việc rút IP pod khỏi endpoints diễn ra bất đồng bộ, nên nếu Kestrel đóng ngay thì request đang bay tới bị 502. Cách sửa: thêm preStop sleep vài giây, nâng HostOptions.ShutdownTimeout và terminationGracePeriodSeconds cho đủ drain request đang chạy, và truyền stoppingToken/CancellationToken xuống DB, HttpClient. Tách readiness (kiểm tra phụ thuộc, để rút pod khỏi load balancer) khỏi liveness (chỉ kiểm tra tiến trình còn sống) để tránh restart dây chuyền. Cấu hình maxUnavailable/maxSurge hợp lý và giữ migration tương thích ngược theo expand/contract vì hai phiên bản chạy song song.",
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
			"id": "wn_async",
			"topic": "Async, Threading & Concurrency",
			"tag": "Async",
			"q": "Tại sao `async/await` không tạo luôn 1 OS Thread mới cho mỗi request cho dễ?",
			"physics": "Mỗi OS Thread mặc định ngốn ~1MB Stack RAM và tốn hàng nghìn CPU chu kỳ cho OS context switching. Nếu có 10.000 kết nối đồng thời, tạo 10.000 thread làm sập RAM và CPU chỉ bận chuyển ngữ cảnh.",
			"senior": "Async State Machine trả Thread về ThreadPool khi chờ I/O qua IOCP/epoll, giúp vài chục thread phục vụ hàng chục nghìn request I/O đồng thời.",
			"exception": "Tác vụ thuần CPU nặng (encode video, ML) không có I/O thì nên offload sang worker/Task.Run có giới hạn concurrency.",
		},
		{
			"id": "wn_httpclient",
			"topic": "Resilience & Observability",
			"tag": "HttpClient",
			"q": "Tại sao không dùng `using (var c = new HttpClient())` mỗi lần gọi API để tự giải phóng?",
			"physics": "Khi `Dispose()` HttpClient, OS đóng kết nối TCP nhưng vẫn giữ socket ở trạng thái `TIME_WAIT` (1–4 phút). Gọi vài trăm request/giây sẽ cạn sạch ephemeral ports -> ném `SocketException`!",
			"senior": "Dùng `IHttpClientFactory` (pool sẵn `HttpMessageHandler` và xoay DNS mỗi 2 phút) hoặc `SocketsHttpHandler` với `PooledConnectionLifetime`.",
			"exception": "Script CLI chạy 1 lần rồi tắt hẳn không cần `IHttpClientFactory`.",
		},
		{
			"id": "wn_di",
			"topic": "DI, Lifetimes & Design",
			"tag": "DI",
			"q": "Tại sao không đăng ký mọi service là `Transient` hoặc mọi service là `Singleton`?",
			"physics": "`Transient` tạo mới liên tục gây rác Gen 0/1 cho GC; `Singleton` dùng chung state xuyên request nên nếu giữ `DbContext` (Scoped) sẽ gây Captive Dependency, memory leak và crash vì DbContext không thread-safe.",
			"senior": "Stateless helper -> Singleton; Request-scoped (DbContext, UnitOfWork, UserContext) -> Scoped; Lightweight stateful ngắn -> Transient.",
			"exception": "Không ngoại lệ với DbContext: luôn là Scoped (hoặc `IDbContextFactory` trong BackgroundService).",
		},
		{
			"id": "wn_msa_sync",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
			"tag": "MSA/Sync",
			"q": "Tại sao Order Service không gọi HTTP thẳng sang Payment, Inventory, Email, Loyalty cùng lúc?",
			"physics": "Gọi chuỗi HTTP đồng bộ nhân xác suất lỗi theo tích (chỉ cần Email Service chậm 5s -> toàn bộ Checkout treo 5s và chết dây chuyền / Cascading Failure).",
			"senior": "Chỉ giữ bước bắt buộc (vd: giữ kho/thanh toán) đồng bộ ngắn có Timeout + Circuit Breaker; các tác vụ phụ (Email, Loyalty, Analytics) đẩy qua Message Queue (MassTransit/RabbitMQ/Kafka).",
			"exception": "Tác vụ cần kết quả tức thì để hiển thị ngay trên màn hình hiện tại (như check tồn kho lúc bấm Mua) vẫn gọi đồng bộ kèm Timeout ngắn.",
		},
		{
			"id": "wn_outbox_inbox",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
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
			"id": "wn_retry_storm",
			"topic": "Resilience & Observability",
			"tag": "Resilience",
			"q": "Tại sao Retry ngay lập tức 3–5 lần khi service kia lỗi lại làm hệ thống chết nặng hơn?",
			"physics": "Khi downstream đang quá tải (CPU 100%), nếu 1.000 client đồng loạt retry ngay lập tức sẽ nhân lưu lượng lên 3.000–5.000 RPS (Retry Storm / Thundering Herd) khiến service kia không bao giờ hồi phục nổi!",
			"senior": "Dùng Polly: **Exponential Backoff + Jitter** (giãn thời gian ngẫu nhiên) kết hợp **Circuit Breaker** (ngắt mạch tạm thời khi tỷ lệ lỗi vượt ngưỡng) và chỉ retry lỗi tạm thời (5xx/timeout), KHÔNG retry 400/409.",
			"exception": "Các thao tác ghi KHÔNG idempotent tuyệt đối không tự động retry trừ khi có Idempotency-Key.",
		},
		{
			"id": "wn_mq_order",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
			"tag": "MQ/Ordering",
			"q": "Tại sao tăng 10 Consumer đọc Kafka/RabbitMQ lại làm đơn hàng bị xử lý sai thứ tự (`PAID` trước `CREATED`)?",
			"physics": "Nếu các event của cùng 1 `orderId` rơi vào nhiều Partition khác nhau hoặc nhiều worker lấy song song không theo key, worker xử lý `PAID` có thể chạy xong trước worker xử lý `CREATED`!",
			"senior": "Dùng `orderId` làm Partition Key (Kafka) hoặc Consistent Hash Exchange (RabbitMQ) để mọi event của cùng 1 đơn hàng đi tuần tự vào đúng 1 partition/consumer.",
			"exception": "Event độc lập không phụ thuộc thứ tự (như gửi email marketing) có thể xử lý song song tự do.",
		},
		{
			"id": "wn_dlq",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
			"tag": "DLQ",
			"q": "Tại sao không để Consumer retry vô hạn 1 message bị lỗi JSON / thiếu field?",
			"physics": "Message lỗi dữ liệu (Poison Pill) sẽ không bao giờ thành công dù retry 1 triệu lần. Nếu cứ đẩy lại đầu queue, nó chiếm 100% worker làm tắc nghẽn toàn bộ các message hợp lệ phía sau!",
			"senior": "Cấu hình `MaxRetryCount` (vd: 3–5 lần) rồi chuyển thẳng sang **Dead Letter Queue (DLQ)** + bắn alert để kỹ sư kiểm tra và replay sau khi sửa bug.",
			"exception": "Không ngoại lệ: mọi production queue bắt buộc phải có DLQ & alert.",
		},
		{
			"id": "wn_gateway",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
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
			"id": "wn_sync_over_async",
			"topic": "Async, Threading & Concurrency",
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
			"id": "wn_valuetask",
			"topic": "Memory, GC & Performance",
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
			"id": "wn_ef_include",
			"topic": "EF Core & Data Access",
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
			"id": "wn_hotpath_alloc",
			"topic": "Memory, GC & Performance",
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
			"id": "wn_async_void",
			"topic": "Async, Threading & Concurrency",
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
			"id": "wn_cache_stampede",
			"topic": "ASP.NET Core Pipeline & Config",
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
			"id": "wn_ef_n1",
			"topic": "EF Core & Data Access",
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
			"id": "wn_iqueryable",
			"topic": "EF Core & Data Access",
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
			"id": "wn_ef_bulk",
			"topic": "EF Core & Data Access",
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
			"id": "wn_cancellation",
			"topic": "Async, Threading & Concurrency",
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
			"id": "wn_configureawait",
			"topic": "Async, Threading & Concurrency",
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
			"id": "wn_timeprovider",
			"topic": "DI, Lifetimes & Design",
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
			"id": "wn_guid_v7",
			"topic": "EF Core & Data Access",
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
			"id": "wn_channel",
			"topic": "Async, Threading & Concurrency",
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
			"id": "wn_async_lock",
			"topic": "Async, Threading & Concurrency",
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
			"id": "wn_parallel_async",
			"topic": "Async, Threading & Concurrency",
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
			"id": "wn_mw_order",
			"topic": "ASP.NET Core Pipeline & Config",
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
			"id": "wn_rate_limit",
			"topic": "Resilience & Observability",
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
			"id": "wn_graceful",
			"topic": "Resilience & Observability",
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
			"id": "wn_kestrel_syncio",
			"topic": "ASP.NET Core Pipeline & Config",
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
			"id": "wn_saga_style",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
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
			"id": "wn_idempotency",
			"topic": "Locking, Oversell & Idempotency",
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
			"id": "wn_fencing",
			"topic": "Locking, Oversell & Idempotency",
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
			"id": "wn_trace_prop",
			"topic": "Resilience & Observability",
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
			"id": "wn_grpc",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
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
			"id": "wn_health_probe",
			"topic": "Resilience & Observability",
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
	"topic_drills": [
		{
			"id": "td_async",
			"topic": "Async, Threading & Concurrency",
			"title": "Async/Await, ThreadPool & Deadlock",
			"summary": "ThreadPool Starvation, ValueTask<T>, async void, ConfigureAwait & CancellationToken",
			"questions": [
				{
					"id": "td_async_1",
					"q": "Đoạn code dưới đây chạy trong ASP.NET Core API dưới tải 200 RPS. Hiện tượng gì xảy ra ở production?",
					"code": "app.MapGet(\"/orders/{id}\", (int id, OrderService svc) =>\n{\n    var order = svc.GetOrderAsync(id).Result;\n    return Results.Ok(order);\n});",
					"options": [
						"ThreadPool Starvation: thread bị block chờ I/O, request mới xếp hàng, CPU thấp nhưng latency tăng vọt",
						"Deadlock ngay ở request đầu tiên vì ASP.NET Core có SynchronizationContext giữ thread của request",
						"Request chạy nhanh hơn vì tránh được chi phí tạo state machine, chỉ tốn thêm một ít bộ nhớ Gen 0",
						"Task chạy trên thread riêng của Kestrel nên `.Result` chỉ chặn request hiện tại, không ảnh hưởng request khác",
					],
					"answer": 0,
					"explain": ".Result giữ cứng ThreadPool thread trong khi continuation sau await bên trong GetOrderAsync lại cần ThreadPool thread để chạy. Dưới tải cao, ThreadPool hill-climbing thêm thread rất chậm (~1-2 thread/giây) khiến API treo dù CPU thấp.",
				},
				{
					"id": "td_async_2",
					"q": "Hàm `GetCachedPriceAsync` trả về `ValueTask<decimal>`. Cách sử dụng nào sau đây gây Undefined Behavior / bug nghiêm trọng?",
					"code": "ValueTask<decimal> vt = GetCachedPriceAsync(sku);\nvar results = await Task.WhenAll(vt.AsTask(), OtherAsync()); // (A)\nvar a = await vt; // (B)\nvar b = await vt; // (C)",
					"options": [
						"Await cùng một ValueTask hai lần (B rồi C), vì nó có thể bọc nguồn pooled đã được tái sử dụng",
						"Await vt đúng một lần ngay tại dòng gọi, vì ValueTask được thiết kế để tiêu thụ ngay sau khi trả về",
						"Gọi `vt.AsTask()` trước khi truyền vào Task.WhenAll, vì AsTask luôn cấp phát một Task mới trên heap",
						"Trả ValueTask<decimal> từ hàm có tỷ lệ hoàn thành đồng bộ cao như cache hit, vì struct này quá lớn",
					],
					"answer": 0,
					"explain": "ValueTask<T> có thể bọc một IValueTaskSource được tái sử dụng (pooled). Await nó 2 lần hoặc gọi .Result trước khi xong có thể đọc nhầm kết quả của request khác hoặc ném InvalidOperationException.",
				},
				{
					"id": "td_async_3",
					"q": "Vì sao `async void` bị xem là 'bom nổ chậm' trong backend .NET?",
					"code": "public async void SendAuditLog(string msg)\n{\n    await _http.PostAsJsonAsync(\"/audit\", msg);\n}",
					"options": [
						"Exception ném ra trong đó không thể catch ở caller và sẽ làm sập toàn bộ process",
						"Trình biên dịch không cho phép dùng `await` bên trong phương thức khai báo `async void`",
						"async void luôn chạy trên UI thread nên chặn Kestrel dù đang chạy trong ứng dụng ASP.NET Core",
						"async void tạo ra một OS thread mới cho mỗi lần gọi, làm cạn dần số thread của tiến trình",
					],
					"answer": 0,
					"explain": "async void không trả về Task để caller await hay gắn try/catch. Mọi unhandled exception được đẩy thẳng lên SynchronizationContext/ThreadPool gây UnhandledException và terminate process.",
				},
				{
					"id": "td_async_4",
					"q": "Khi nào bạn BẮT BUỘC phải viết `.ConfigureAwait(false)` trong code C# hiện đại?",
					"options": [
						"Khi viết thư viện NuGet/SDK dùng chung mà caller có thể chạy trên WPF, WinForms hoặc ASP.NET cũ",
						"Ở mọi dòng `await` trong Minimal API của ASP.NET Core, để continuation không phải quay lại request thread",
						"Bên trong BackgroundService, để tránh Captive Dependency khi Worker truy cập DbContext sau mỗi await",
						"Khi dùng System.Threading.Channels, vì ChannelReader.ReadAsync luôn cần tách khỏi context của producer",
					],
					"answer": 0,
					"explain": "ASP.NET Core không có SynchronizationContext nên .ConfigureAwait(false) là thừa trong app API. Nhưng thư viện dùng chung (SDK) phải dùng .ConfigureAwait(false) để tránh deadlock nếu caller trên WinForms/WPF gọi .Result.",
				},
				{
					"id": "td_async_5",
					"q": "Khi user bấm F5 hoặc Gateway timeout sau 5s, làm sao để DB query 30s trong ASP.NET Core tự động huỷ ngay?",
					"options": [
						"Nhận `CancellationToken ct` ở endpoint rồi truyền xuống `ToListAsync(ct)` và `SaveChangesAsync(ct)`",
						"Bọc truy vấn trong `Task.Run(() => ...)` để khi client ngắt thì ThreadPool tự dừng thread đang chạy truy vấn",
						"Đặt `Response.StatusCode = 499` trong middleware, driver sẽ hiểu mã này là tín hiệu huỷ truy vấn",
						"Gọi `GC.Collect()` trong IExceptionHandler để ngắt các Task đang chờ DB sau khi client đóng kết nối",
					],
					"answer": 0,
					"explain": "Kestrel gắn `HttpContext.RequestAborted` vào `CancellationToken` parameter của endpoint. Truyền `ct` xuống EF Core/ADO.NET/HttpClient giúp driver gửi lệnh hủy tới DB ngay khi client ngắt kết nối.",
				},
			],
		},
		{
			"id": "td_concurrency",
			"topic": "Async, Threading & Concurrency",
			"title": "Concurrency, Lock Ordering, SemaphoreSlim & Channel<T>",
			"summary": "Deadlock prevention, System.Threading.Lock (.NET 9), SemaphoreSlim, ConcurrentDictionary & Channel<T>",
			"questions": [
				{
					"id": "td_conc_1",
					"q": "Hai request chuyển tiền chạy song song: Req 1 chuyển `Acc#10 -> Acc#20`, Req 2 chuyển `Acc#20 -> Acc#10`. Cách nào triệt tiêu hoàn toàn nguy cơ Deadlock?",
					"code": "await TransferAsync(fromId: 10, toId: 20, amount: 50);\nawait TransferAsync(fromId: 20, toId: 10, amount: 30);",
					"options": [
						"Luôn khoá theo ID tăng dần (`OrderBy(a => a.Id)`) trước khi cập nhật, để mọi transaction cùng thứ tự",
						"Tăng `CommandTimeout` lên 120 giây để transaction đến sau có đủ thời gian chờ transaction đang giữ khoá",
						"Đổi isolation từ ReadCommitted sang Serializable để DB tự tuần tự hoá hai transfer mà không cần đổi code",
						"Chạy hai UPDATE bằng `Task.WhenAll` trên cùng một connection để DB thực hiện cả hai trong một lần khoá",
					],
					"answer": 0,
					"explain": "Deadlock xảy ra do Circular Wait (Req 1 giữ 10 chờ 20, Req 2 giữ 20 chờ 10). Sắp xếp tài nguyên theo thứ tự xác định (min ID -> max ID) phá vỡ điều kiện Circular Wait ở cả C# lock lẫn DB row locks.",
				},
				{
					"id": "td_conc_2",
					"q": "Trong .NET 9, đoạn code nào dùng đúng `System.Threading.Lock` mới và đoạn nào bị lỗi biên dịch?",
					"code": "private readonly Lock _gate = new();\n// A: using (_gate.EnterScope()) { _count++; }\n// B: lock (_gate) { await SaveAsync(); }",
					"options": [
						"A hợp lệ và nhanh hơn Monitor; B không biên dịch được vì không được `await` bên trong `lock`",
						"Cả A và B đều hợp lệ trên .NET 9, vì Lock mới cho phép `await` bên trong khối lock",
						"A lỗi vì Lock không có `EnterScope()`, chỉ có `Enter()`/`Exit()`; B hợp lệ và an toàn khi có await",
						"Cả A và B biên dịch được, nhưng B gây ThreadPool Starvation còn A thì an toàn tuyệt đối",
					],
					"answer": 0,
					"explain": "System.Threading.Lock (.NET 9) dùng `EnterScope()` (trả về ref struct Scope) nhanh hơn Monitor trên object. Tuy nhiên, cả `lock` lẫn `EnterScope()` đều gắn chặt với Thread ID nên compiler C# cấm `await` bên trong.",
				},
				{
					"id": "td_conc_3",
					"q": "Đoạn code dùng `SemaphoreSlim` để bảo vệ critical section async có lỗi chí mạng gì ở production?",
					"code": "await _sem.WaitAsync(ct);\nawait _paymentClient.ChargeAsync(req, ct);\n_sem.Release();",
					"options": [
						"Nếu `ChargeAsync` ném exception hay bị huỷ thì `Release()` không chạy, mọi request sau bị kẹt mãi",
						"`WaitAsync` chỉ cho phép một thread duy nhất của ThreadPool gọi vào, nên các request khác bị loại ngay",
						"`SemaphoreSlim(1, 1)` khoá luôn cả các pod Kubernetes khác nên throughput toàn cụm giảm về một",
						"Phải gọi `Release(0)` thay vì `Release()` để semaphore không tăng quá số lượng ban đầu của nó",
					],
					"answer": 0,
					"explain": "Luôn phải bọc phần sau `await _sem.WaitAsync(ct)` trong `try { ... } finally { _sem.Release(); }` để đảm bảo nhả semaphore dù có exception xảy ra.",
				},
				{
					"id": "td_conc_4",
					"q": "Lỗi tiềm ẩn khi dùng `ConcurrentDictionary.GetOrAdd(key, factory)` để khởi tạo một resource đắt tiền (như HttpClient/Connection) là gì?",
					"code": "var client = _clients.GetOrAdd(tenantId, id => CreateExpensiveClient(id));",
					"options": [
						"`valueFactory` có thể chạy 2 lần song song khi hai thread cùng miss key, resource thừa bị bỏ rơi",
						"Dictionary ném `InvalidOperationException` khi hai thread cùng gọi `GetOrAdd` với một key chưa tồn tại",
						"`GetOrAdd` khoá toàn bộ dictionary trong lúc chạy factory nên các key khác cũng phải chờ theo",
						"Kiểu `ConcurrentDictionary` chỉ cho phép key là số nguyên, nên tenantId dạng chuỗi sẽ không tìm được",
					],
					"answer": 0,
					"explain": "ConcurrentDictionary không giữ lock trong lúc thực thi `valueFactory`. Nếu cần đảm bảo factory chỉ chạy đúng 1 lần, hãy lưu `ConcurrentDictionary<string, Lazy<Client>>`.",
				},
				{
					"id": "td_conc_5",
					"q": "Vì sao `Channel.CreateBounded<Job>(1000)` vượt trội hơn `BlockingCollection<Job>` và `Channel.CreateUnbounded<Job>()` trong ASP.NET Core Worker?",
					"options": [
						"Bounded Channel cho `await ReadAsync` không chặn thread và có backpressure chống OOM khi producer nhanh hơn",
						"Channel<T> tự lưu các job xuống đĩa nên khi pod restart thì hàng đợi vẫn còn nguyên dữ liệu chưa xử lý xong",
						"BlockingCollection<T> không thread-safe khi có nhiều consumer nên cần tự bọc lock quanh mỗi lần Take",
						"Unbounded Channel nhanh hơn vì không phải cấp phát bộ nhớ trước, nên không bao giờ bị đầy hàng đợi",
					],
					"answer": 0,
					"explain": "BlockingCollection.Take() block cứng 1 OS thread khi rỗng. Unbounded Channel không giới hạn queue nên dễ nổ OOM nếu consumer chậm. Bounded Channel vừa async hoàn toàn vừa có backpressure (`FullMode.Wait`).",
				},
			],
		},
		{
			"id": "td_efcore",
			"topic": "EF Core & Data Access",
			"title": "EF Core Tracking, N+1 & ExecuteUpdateAsync",
			"summary": "IQueryable vs IEnumerable, AsNoTracking + Projection, AsSplitQuery & Bulk Operations",
			"questions": [
				{
					"id": "td_ef_1",
					"q": "Hàm repository dưới đây có lỗi hiệu năng nghiêm trọng gì khi bảng `Orders` có 2 triệu dòng?",
					"code": "public IEnumerable<Order> GetAll() => _db.Orders;\n// Controller:\nvar recent = repo.GetAll().Where(o => o.UserId == 42).Take(10).ToList();",
					"options": [
						"`IEnumerable<Order>` làm `.Where()` và `.Take(10)` chạy trên RAM sau khi tải toàn bộ 2 triệu dòng",
						"EF Core tự dịch `IEnumerable` thành `WHERE` ở phía DB nên đoạn code này chạy tốt và không có vấn đề gì",
						"Thiếu `AsNoTracking()` nên ném `NullReferenceException` khi controller truy cập `UserId` của order đầu tiên",
						"`Take(10)` không được hỗ trợ trên `IEnumerable`, nên LINQ trả về toàn bộ kết quả thay vì 10 dòng đầu",
					],
					"answer": 0,
					"explain": "Khi chuyển `DbSet` (`IQueryable`) sang `IEnumerable`, các toán tử LINQ phía sau dùng `Enumerable.Where` (LINQ to Objects) thay vì `Queryable.Where` (Expression Tree -> SQL).",
				},
				{
					"id": "td_ef_2",
					"q": "Khi query 1 Order kèm 3 collection 1-nhiều (`Items`, `Payments`, `AuditLogs`), câu SQL đơn lẻ của EF Core gặp vấn đề gì và sửa thế nào?",
					"code": "var orders = await db.Orders\n  .Include(o => o.Items)\n  .Include(o => o.Payments)\n  .Include(o => o.AuditLogs)\n  .ToListAsync(ct);",
					"options": [
						"Cartesian Explosion: các `LEFT JOIN` nhân số dòng lặp dữ liệu Order; sửa bằng `AsSplitQuery()` hoặc `Select` DTO",
						"EF Core chỉ cho phép `Include` tối đa hai collection trong một truy vấn nên câu thứ ba ném exception khi chạy",
						"Ba `Include` cùng lúc gây Deadlock ở mức transaction; sửa bằng cách hạ isolation xuống ReadUncommitted cho truy vấn",
						"Truy vấn bắt buộc phải bật Lazy Loading Proxies, nếu không các collection luôn trả về danh sách rỗng",
					],
					"answer": 0,
					"explain": "Nhiều `LEFT JOIN` trên các quan hệ 1-nhiều độc lập nhân số dòng theo tích (10 × 5 × 10 = 500 dòng cho 1 Order). `.AsSplitQuery()` tách thành các `SELECT` riêng biệt, hoặc dùng `.Select()` chỉ lấy field cần thiết.",
				},
				{
					"id": "td_ef_3",
					"q": "Tại sao endpoint chỉ đọc danh sách nên dùng `.AsNoTracking().Select(x => new Dto(...))` thay vì query entity bình thường?",
					"options": [
						"Không tạo snapshot trong ChangeTracker nên giảm RAM/CPU, và SQL chỉ `SELECT` đúng các cột của DTO",
						"AsNoTracking giúp SQL Server tự tạo thêm index phù hợp cho các cột nằm trong mệnh đề `WHERE` của truy vấn",
						"`Select` sang DTO tự động cache kết quả vào Redis nên lần gọi sau không tốn truy vấn DB nữa",
						"Thiếu AsNoTracking thì `ToListAsync()` bị chuyển sang chạy đồng bộ và chặn thread của request",
					],
					"answer": 0,
					"explain": "ChangeTracker lưu bản sao mọi entity được track để phát hiện thay đổi khi SaveChanges(). Với read-only endpoint, AsNoTracking() + Select() DTO giảm mạnh memory allocation và network payload.",
				},
				{
					"id": "td_ef_4",
					"q": "Cần đánh dấu `Status = Expired` cho 50.000 đơn hàng quá hạn. Cách nào tối ưu nhất trong EF Core 8/9?",
					"code": "await db.Orders\n  .Where(o => o.Status == Status.Pending && o.CreatedAt < cutoff)\n  .ExecuteUpdateAsync(s => s.SetProperty(o => o.Status, Status.Expired), ct);",
					"options": [
						"Dùng `ExecuteUpdateAsync` như trên: một câu `UPDATE ... WHERE` chạy ở DB, không nạp entity vào RAM",
						"`ToListAsync()` rồi `foreach` sửa `Status` và gọi `SaveChangesAsync()` một lần ở cuối để gom transaction",
						"Gọi `SaveChangesAsync()` sau mỗi dòng trong `foreach`, để mỗi bản ghi được commit độc lập và an toàn hơn",
						"`AsNoTracking()` rồi `UpdateRange()` + `SaveChangesAsync()`, vì entity không theo dõi thì cập nhật nhanh hơn",
					],
					"answer": 0,
					"explain": "`ExecuteUpdateAsync` / `ExecuteDeleteAsync` (.NET 7+) thực thi thẳng 1 câu SQL tại DB, tránh nạp 50.000 entity vào ChangeTracker và tránh 50.000 lệnh UPDATE lẻ. Lưu ý: nó bỏ qua EF Interceptors/Domain Events.",
				},
				{
					"id": "td_ef_5",
					"q": "Vòng lặp `foreach (var order in orders)` truy cập `order.Items.Count` khi bật `UseLazyLoadingProxies()` gây lỗi gì?",
					"options": [
						"N+1 Query: một truy vấn lấy `orders` rồi thêm N truy vấn riêng cho `order.Items` ở mỗi vòng lặp",
						"EF Core tự gộp thành một câu JOIN duy nhất nhờ proxy theo dõi mọi navigation trong vòng lặp",
						"Chỉ tải `Items` của phần tử đầu tiên rồi dùng lại kết quả cho các order còn lại trong danh sách",
						"`OutOfMemoryException` ngay tại dòng `foreach` vì proxy tải cả bảng Items vào bộ nhớ một lần",
					],
					"answer": 0,
					"explain": "Lazy Loading âm thầm bắn 1 round-trip SQL mỗi lần chạm navigation property trong vòng lặp (hoặc khi JSON serializer serialize object). Nên tắt Lazy Loading và dùng projection/eager loading.",
				},
			],
		},
		{
			"id": "td_oversell",
			"topic": "Locking, Oversell & Idempotency",
			"title": "Oversell, RowVersion & Idempotency-Key",
			"summary": "Atomic ExecuteUpdateAsync, Optimistic Concurrency (RowVersion/xmin), Idempotency-Key & Fencing Token",
			"questions": [
				{
					"id": "td_over_1",
					"q": "Trong Flash Sale chỉ còn `Stock = 1`, 50 request đến cùng lúc chạy đoạn code sau. Điều gì xảy ra?",
					"code": "var p = await db.Products.FindAsync(id, ct);\nif (p!.Stock < qty) return Results.Conflict();\np.Stock -= qty;\nawait db.SaveChangesAsync(ct);",
					"options": [
						"Oversell (Lost Update): nhiều request cùng đọc `Stock = 1`, cùng trừ về 0 và cùng thành công, bán lố hàng",
						"EF Core tự khoá dòng `Products` ngay lúc `FindAsync` nên chỉ một request qua được, các request còn lại chờ",
						"`SaveChangesAsync` tự kiểm tra `Stock >= 0` theo model nên request thứ hai bị từ chối mà không cần cấu hình",
						"SQL Server tự nâng giao dịch lên Serializable khi phát hiện nhiều request cùng ghi một dòng sản phẩm",
					],
					"answer": 0,
					"explain": "Read-Then-Write không có lock hay concurrency token sẽ bị Lost Update dưới ReadCommitted. Nhiều transaction cùng đọc Stock = 1 trước khi bất kỳ ai kịp commit.",
				},
				{
					"id": "td_over_2",
					"q": "Cách nào chống Oversell hiệu năng cao nhất (không cần retry vòng lặp) cho thao tác trừ tồn kho đơn giản?",
					"code": "var rows = await db.Products\n  .Where(p => p.Id == id && p.Stock >= qty)\n  .ExecuteUpdateAsync(s => s.SetProperty(p => p.Stock, p => p.Stock - qty), ct);",
					"options": [
						"`ExecuteUpdateAsync` với `WHERE Stock >= qty`, kiểm tra `rows == 0` để trả `409 Conflict` cho request sau",
						"Đọc bằng `AsNoTracking().FindAsync()` trước để kiểm tra tồn kho, sau đó mới gọi `SaveChangesAsync()`",
						"Bọc logic trong `lock(typeof(Product))` ở Controller, vì khoá này có hiệu lực xuyên suốt 5 pod Kubernetes",
						"Đổi khoá chính sang `Guid.NewGuid()` để các request song song không đụng cùng một dòng sản phẩm",
					],
					"answer": 0,
					"explain": "Đẩy điều kiện `Stock >= qty` xuống thẳng câu lệnh SQL `UPDATE` là atomic ở mức row lock của DB. Chỉ số lượng request đủ tồn kho mới có `affectedRows == 1`; các request sau nhận `0`.",
				},
				{
					"id": "td_over_3",
					"q": "Khi dùng Optimistic Concurrency trong EF Core (`[Timestamp] byte[] RowVersion` hoặc Postgres `uint Version` + `.IsRowVersion()` ánh xạ `xmin`), chuyện gì xảy ra nếu 2 request cùng sửa 1 dòng?",
					"options": [
						"Request sau thấy `WHERE RowVersion = @old` không khớp (0 dòng), EF ném `DbUpdateConcurrencyException`",
						"DB tự động hợp nhất (merge) hai thay đổi theo từng cột, nên cả hai request đều thành công",
						"Request đến sau ghi đè âm thầm lên bản ghi của request trước vì token chỉ dùng để audit",
						"EF Core tự retry không giới hạn cho đến khi `SaveChanges` thành công, người gọi không phải xử lý gì",
					],
					"answer": 0,
					"explain": "Optimistic Concurrency không giữ lock lâu; nó kiểm tra version lúc `UPDATE`. Nếu version đã đổi, `DbUpdateConcurrencyException` được ném ra để app quyết định retry có giới hạn hoặc trả `409 Conflict`.",
				},
				{
					"id": "td_over_4",
					"q": "Vì sao API `POST /payments` đã bọc trong `DB Transaction` nhưng vẫn có thể trừ tiền khách 2 lần khi mạng 4G chập chờn?",
					"options": [
						"Server đã commit xong nhưng gói `200 OK` bị rớt, client retry như request mới; cần `Idempotency-Key`",
						"DB Transaction không hoạt động cùng `async/await` nên lệnh trừ tiền có thể được commit hai lần",
						"Kestrel tự động chạy lại mọi `POST` đến khi nhận được phản hồi thành công từ ứng dụng của bạn",
						"Thiếu `AsSplitQuery()` nên truy vấn kiểm tra số dư đọc trùng hai dòng và trừ tiền hai lần",
					],
					"answer": 0,
					"explain": "DB Transaction chỉ bảo vệ tính toàn vẹn trong 1 request. Để chống duplicate từ network retry, client phải gửi `Idempotency-Key` (UUID) và server lưu Unique Key + response để trả lại kết quả cũ.",
				},
				{
					"id": "td_over_5",
					"q": "Pod A lấy được Redis Lock (`TTL = 10s`), nhưng bị GC Pause 12 giây nên hết hạn lock; Pod B lấy lock ghi DB xong thì Pod A tỉnh dậy ghi đè tiếp. Giải pháp triệt để là gì?",
					"options": [
						"Dùng Fencing Token tăng dần hoặc RowVersion/xmin ở DB để DB từ chối lượt ghi mang token cũ hơn",
						"Tăng TTL của Redis Lock lên 1 giờ, để Pod bị GC Pause vẫn còn giữ khoá khi tỉnh dậy",
						"Tắt Garbage Collector trên Pod A bằng cấu hình runtime để không còn GC Pause kéo dài",
						"Thay Redis Lock bằng `System.Threading.Lock`, vì khoá của tiến trình không bị hết hạn theo TTL",
					],
					"answer": 0,
					"explain": "Distributed lock thuần dựa trên TTL không an toàn tuyệt đối trước GC pause/clock drift. Tầng lưu trữ (DB) phải kiểm tra Fencing Token (`WHERE token < @newToken`) hoặc `RowVersion`.",
				},
			],
		},
		{
			"id": "td_outbox",
			"topic": "Distributed: Outbox/Inbox/Saga/MQ",
			"title": "Outbox (MassTransit/CAP), Inbox & Kafka/RabbitMQ",
			"summary": "Dual-write problem, MassTransit EF Outbox vs DotNetCore.CAP, Inbox deduplication, Partition Key & DLQ",
			"questions": [
				{
					"id": "td_out_1",
					"q": "Phát biểu nào ĐÚNG về Outbox Pattern trong hệ sinh thái .NET & EF Core?",
					"options": [
						"EF Core không có Outbox built-in; cần MassTransit EF Outbox, DotNetCore.CAP hoặc bảng Outbox tự viết",
						"EF Core 8 có sẵn `db.EnableOutbox()` nên không cần thêm thư viện hay bảng phụ nào cho việc publish event",
						"Gọi `SaveChangesAsync()` rồi `bus.Publish()` liền nhau đã đảm bảo không bao giờ mất event, kể cả khi crash",
						"Outbox chỉ dùng được với MongoDB, còn Postgres và SQL Server không thể ghi message chung transaction",
					],
					"answer": 0,
					"explain": "EF Core chỉ là ORM, không tích hợp Outbox/Message Broker. Gọi SaveChangesAsync rồi Publish tách rời gây lỗi Dual-Write nếu app crash giữa 2 dòng. MassTransit EF Outbox hoặc DotNetCore.CAP lưu message vào DB trong cùng transaction.",
				},
				{
					"id": "td_out_2",
					"q": "Trong cấu hình MassTransit dưới đây, `UseBusOutbox()` kết hợp `InboxState` giải quyết 2 bài toán nào?",
					"code": "x.AddEntityFrameworkOutbox<AppDbContext>(o => {\n  o.UsePostgres();\n  o.UseBusOutbox();\n});",
					"options": [
						"Outbox chống mất event khi crash sau SaveChanges; Inbox lọc trùng `MessageId` khi broker giao lại",
						"Thay thế hoàn toàn RabbitMQ/Kafka bằng bảng Postgres nên không cần broker khi dùng cấu hình này",
						"Tự động nén payload JSON bằng Brotli trước khi lưu vào bảng, giúp giảm dung lượng lưu trữ outbox",
						"Cho phép Consumer bỏ qua `CancellationToken` vì message đã được lưu bền vững trong cùng transaction",
					],
					"answer": 0,
					"explain": "Outbox đảm bảo Atomicity giữa ghi DB và publish event. Ở phía Consumer, Broker (RabbitMQ/Kafka) đảm bảo At-Least-Once nên có thể giao trùng -> bảng InboxState chặn xử lý lặp.",
				},
				{
					"id": "td_out_3",
					"q": "Khi scale lên 8 Consumer đọc Kafka cho topic `order-events`, sự kiện `ORDER_PAID` bị xử lý TRƯỚC `ORDER_CREATED`. Nguyên nhân và cách sửa?",
					"options": [
						"Message không có Partition Key nên hai event rơi vào hai partition khác nhau; dùng `orderId` làm key",
						"Kafka không đảm bảo thứ tự ngay cả trong cùng một partition, nên phải tự sắp xếp lại ở Consumer",
						"Consumer dùng `async/await` thay vì `.Result`, nên tác vụ hoàn tất không theo đúng thứ tự gửi",
						"Phải giảm xuống còn một Consumer cho toàn hệ thống, vì mọi topic chỉ cho phép một Consumer đọc",
					],
					"answer": 0,
					"explain": "Kafka chỉ đảm bảo thứ tự nghiêm ngặt bên trong CÙNG 1 Partition. Đặt `orderId` làm Message/Partition Key đảm bảo mọi event của cùng 1 đơn hàng đi tuần tự vào đúng 1 partition.",
				},
				{
					"id": "td_out_4",
					"q": "Một message bị sai schema JSON (Poison Pill) liên tục fail khi Consumer parse. Nếu để retry vô hạn về đầu queue sẽ gây ra hậu quả gì?",
					"options": [
						"Chiếm worker và làm tắc các message hợp lệ phía sau; cần giới hạn retry rồi chuyển sang DLQ kèm alert",
						"Message tự được sửa lại schema sau khoảng 10 lần retry nhờ cơ chế schema evolution của broker",
						"Broker tự xoá message sau 30 giây mà không cần cấu hình nào, nên hàng đợi không bao giờ bị tắc",
						"Tốc độ xử lý của các partition khác tăng lên vì Consumer bận retry nên ít tranh chấp tài nguyên",
					],
					"answer": 0,
					"explain": "Poison Pill không bao giờ xử lý thành công dù retry bao nhiêu lần. Phải giới hạn retry (vd 3-5 lần) rồi chuyển sang DLQ + bắn alert để kỹ sư kiểm tra.",
				},
				{
					"id": "td_out_5",
					"q": "Tại sao gửi Email xác nhận, cộng điểm Loyalty và đẩy Analytics KHÔNG nên gọi HTTP đồng bộ từ `OrderService.Checkout()`?",
					"options": [
						"Cascading Failure khi Email chậm/chết kéo dài Checkout, và spike Flash Sale đổ thẳng xuống service phụ",
						"Email, Loyalty và Analytics luôn cần transaction phân tán 2PC với Order DB, điều mà HTTP không hỗ trợ được",
						"Mỗi lời gọi HTTP đồng bộ bị Kestrel giới hạn tối đa 1 giây nên các tác vụ phụ thường bị cắt ngang",
						"Gọi đồng bộ làm mất thứ tự sự kiện, còn queue thì luôn đảm bảo thứ tự toàn cục giữa mọi consumer",
					],
					"answer": 0,
					"explain": "Các side-effect không cần kết quả tức thì cho UI nên đẩy qua Message Queue (Outbox + Worker) để decouple, tăng availability và làm phẳng tải (load leveling).",
				},
			],
		},
		{
			"id": "td_resilience",
			"topic": "Resilience & Observability",
			"title": "Resilience, Polly, Rate Limit & Graceful Shutdown",
			"summary": "HttpClient Socket Exhaustion, Polly Backoff+Jitter+Breaker, Rate Limiter & K8s Graceful Shutdown",
			"questions": [
				{
					"id": "td_res_1",
					"q": "Đoạn code tạo `new HttpClient()` trong `using` ở mỗi request gây lỗi gì ở traffic cao, và `static HttpClient` mặc định bị lỗi gì?",
					"code": "using var client = new HttpClient();\nvar res = await client.GetAsync(url, ct);",
					"options": [
						"`new HttpClient()` gây cạn socket (`TIME_WAIT`), `static` không cập nhật DNS; dùng `IHttpClientFactory`",
						"`using` quanh HttpClient gây memory leak vì handler bên trong không bao giờ được giải phóng",
						"`static HttpClient` không thread-safe khi nhiều request gọi `GetAsync` song song nên hay ném exception ngẫu nhiên",
						"`IHttpClientFactory` tạo một kết nối TCP mới cho mỗi request nên luôn chậm hơn so với dùng `static`",
					],
					"answer": 0,
					"explain": "Dispose HttpClient đóng TCP connection nhưng OS giữ socket ở TIME_WAIT nhiều phút -> cạn ephemeral ports. `IHttpClientFactory` pool HttpMessageHandler và xoay vòng định kỳ (mặc định 2 phút) để refresh DNS.",
				},
				{
					"id": "td_res_2",
					"q": "Khi Payment Gateway trả `503 Service Unavailable` do quá tải, chiến lược Retry nào của Polly là chuẩn Production?",
					"options": [
						"Exponential Backoff + Jitter + Circuit Breaker, và chỉ retry `GET` hoặc `POST` có `Idempotency-Key`",
						"Retry ngay lập tức 5 lần liên tiếp không chờ, để tận dụng thời điểm service vừa phục hồi",
						"Retry cả lỗi `400` và `401` vì đó có thể là lỗi tạm thời do token hết hạn hoặc dữ liệu lỗi",
						"Tăng Timeout lên 5 phút và bỏ retry, để một request duy nhất chờ cho đến khi Payment phản hồi",
					],
					"answer": 0,
					"explain": "Retry ngay lập tức gây Retry Storm (nhân tải gấp 5 lần đánh sập service đang yếu). Exponential Backoff + Jitter giãn đều request, còn Circuit Breaker ngắt mạch bảo vệ cả hai phía.",
				},
				{
					"id": "td_res_3",
					"q": "Nhược điểm của `FixedWindowRateLimiter` (100 req/phút) trong `AddRateLimiter` khi chạy 10 Pod Kubernetes là gì?",
					"options": [
						"Lọt gấp đôi quanh mốc chuyển phút, và bộ đếm trong RAM từng Pod nên 10 Pod thành 1.000 req/phút",
						"Chặn luôn cả Liveness Probe mặc định của Kubernetes nên Pod bị restart liên tục khi vượt giới hạn",
						"Không thể trả HTTP 429, chỉ trả được 503 vì middleware không có quyền ghi status code của response",
						"Chỉ chạy được với Minimal API, còn Controller truyền thống không áp dụng được rate limiting",
					],
					"answer": 0,
					"explain": "Fixed Window dễ bị burst gấp đôi ở ranh giới cửa sổ thời gian, và in-memory rate limiter không đồng bộ giữa các Pod. Production multi-pod cần Redis + Sliding Window/Token Bucket ở Gateway.",
				},
				{
					"id": "td_res_4",
					"q": "Khi rolling update trên Kubernetes, vì sao hay xuất hiện lỗi `502 Bad Gateway` trong vài giây đầu dù đã có `CancellationToken`?",
					"options": [
						"Kestrel tắt ngay khi nhận `SIGTERM` trước khi endpoints rút IP Pod; thêm `preStop: sleep 5` + `ShutdownTimeout`",
						"Request bị cắt vì `RequestTimeout` mặc định của Kestrel chỉ là 5 giây nên cần tăng lên 60 giây cho mọi route",
						"Do `UseAuthorization()` đứng trước `UseAuthentication()` nên request lúc deploy bị từ chối bằng mã 502",
						"Do `IHttpClientFactory` giữ socket cũ của Pod đã tắt nên lời gọi outbound bị Gateway báo 502 cho client",
					],
					"answer": 0,
					"explain": "Việc cập nhật iptables/endpoints của kube-proxy diễn ra bất đồng bộ với `SIGTERM`. Thêm lifecycle `preStop` (sleep 5s) giúp traffic mới ngừng bay vào Pod trong lúc Kestrel drain các request đang chạy.",
				},
				{
					"id": "td_res_5",
					"q": "Tại sao Kubernetes Liveness Probe (`/healthz`) KHÔNG nên query kiểm tra Postgres hay Redis?",
					"options": [
						"DB giật 3 giây khiến K8s restart đồng loạt cả cụm, tạo bão connection làm DB sập tiếp (Death Spiral)",
						"Mỗi lần probe mở thêm một connection mới tới DB mà không bao giờ đóng, nên Postgres hết slot sau vài phút",
						"Liveness thất bại chỉ làm Pod bị rút khỏi Service chứ không restart, nên kiểm tra DB ở đây là vô nghĩa",
						"Kubernetes chỉ gọi probe một lần lúc khởi động nên mọi kiểm tra sau đó trong `/healthz` đều bị bỏ qua",
					],
					"answer": 0,
					"explain": "Tách rõ Liveness (`/healthz`: chỉ check app process sống) và Readiness (`/readyz`: check DB/Redis/Broker để tạm rút Pod khỏi Load Balancer mà không restart Pod).",
				},
			],
		},
		{
			"id": "td_memory",
			"topic": "Memory, GC & Performance",
			"title": "Memory, Span<T>, LOH & [LoggerMessage]",
			"summary": "LOH (>=85KB), ArrayPool<T>, Span<T> 0-alloc, [LoggerMessage] Source Generator & dotnet-gcdump",
			"questions": [
				{
					"id": "td_mem_1",
					"q": "Vì sao cấp phát liên tục mảng `new byte[100_000]` trên hot path lại làm RAM tiến trình tăng cao và GC nặng nề?",
					"options": [
						"Object >= 85.000 bytes vào LOH, ít được compact nên phân mảnh và kéo theo Gen 2 GC",
						"Mảng 100KB được cấp phát trên Stack của thread nên chạm giới hạn và gây StackOverflow",
						"CLR không bao giờ thu hồi `byte[]`, chỉ giải phóng khi tiến trình kết thúc hoặc khi gọi Dispose",
						"Mảng từ 85KB tự chuyển sang Pinned Object Heap nên GC không còn compact được Gen 0 và Gen 1",
					],
					"answer": 0,
					"explain": "Mọi object >= 85KB vào LOH (thu hồi cùng Gen 2 GC). Cấp phát/hủy liên tục gây phân mảnh LOH; giải pháp chuẩn là thuê/trả buffer qua `ArrayPool<byte>.Shared`.",
				},
				{
					"id": "td_mem_2",
					"q": "Vì sao `Span<T>` giúp parse chuỗi trên hot path đạt 0-allocation, nhưng lại không thể làm field của một `class` hoặc dùng qua `await`?",
					"code": "ReadOnlySpan<char> code = header.AsSpan().Slice(0, 8);",
					"options": [
						"`Span<T>` là `ref struct` chỉ sống trên Stack nên không thể là field của class hay sống qua ranh giới `await`",
						"`Span<T>` là reference type nằm ở LOH nên bị giới hạn khi lưu làm field và không dùng được qua await",
						"`Span<T>` tự khoá thread hiện tại bằng Monitor nên không thể giữ qua ranh giới `await` giữa các thread",
						"`Span<T>` chỉ dùng được trong dự án NativeAOT, còn JIT thông thường không cho phép lưu làm field của class",
					],
					"answer": 0,
					"explain": "`Span<T>` là `ref struct` (stack-only). Nếu cần truyền lát cắt bộ nhớ qua biên `await` hoặc lưu trong field của class, hãy dùng `Memory<T>` / `ReadOnlyMemory<T>`.",
				},
				{
					"id": "td_mem_3",
					"q": "Trên hot path 10.000 RPS, `[LoggerMessage]` hơn `logger.LogInformation(\"Order {Id}\", orderId)` ở điểm nào?",
					"code": "[LoggerMessage(Level = LogLevel.Information, Message = \"Order {Id}\")]\npublic static partial void LogOrder(this ILogger logger, long id);",
					"options": [
						"Source Generator kiểm tra `IsEnabled` trước và không boxing `long` hay cấp phát mảng `params object[]`",
						"`[LoggerMessage]` tự đẩy log lên OpenTelemetry Collector mà không cần thêm cấu hình exporter hay endpoint nào",
						"`[LoggerMessage]` ghi log vào SQL Server nhanh hơn Serilog nhờ cơ chế bulk insert được tích hợp sẵn trong thư viện",
						"`[LoggerMessage]` loại bỏ hoàn toàn I/O đĩa khi ghi log vì kết quả luôn được giữ lại trong bộ nhớ của tiến trình",
					],
					"answer": 0,
					"explain": "`LogInformation(string, params object[])` luôn cấp phát mảng `object[]` và box value types (`int`, `long`, `Guid`) kể cả khi LogLevel bị tắt. `[LoggerMessage]` (.NET 6+) tạo code strongly-typed 0-alloc.",
				},
				{
					"id": "td_mem_4",
					"q": "Nghi ngờ service .NET trên production bị Memory Leak (Gen 2 & LOH tăng liên tục không giảm). Quy trình điều tra chuẩn nhất là gì?",
					"options": [
						"Xem `gen-2-gc-count`/`loh-size` bằng `dotnet-counters`, rồi `dotnet-gcdump collect` để soi GC Root",
						"Gọi `GC.Collect(2)` mỗi 5 giây bằng BackgroundService để ép bộ nhớ không bao giờ tăng quá mức",
						"Khởi động lại pod mỗi đêm bằng CronJob mà không đo, vì leak rồi sẽ tự biến mất sau restart",
						"Tăng `DOTNET_GCHeapHardLimit` gấp 10 lần để GC có nhiều chỗ hơn và tự dọn leak hiệu quả hơn",
					],
					"answer": 0,
					"explain": "`dotnet-gcdump` chỉ thu thập đồ thị tham chiếu object (GC Roots) nên file nhẹ và ít làm treo app hơn full memory dump, giúp tìm nhanh nguyên nhân (event chưa hủy đăng ký, cache không giới hạn, CancellationTokenSource chưa Dispose).",
				},
				{
					"id": "td_mem_5",
					"q": "Khi cần cấp phát buffer cố định (pinned) cho I/O hoặc native interop trong .NET 5+ mà không cản trở GC compact Gen 0/1, ta dùng API nào?",
					"options": [
						"`GC.AllocateArray<byte>(size, pinned: true)` để cấp phát thẳng vào Pinned Object Heap (POH)",
						"`fixed (byte* p = new byte[1024])` giữ mãi trong vòng lặp chạy nền suốt vòng đời tiến trình",
						"`stackalloc byte[1_000_000]` để buffer nằm trên Stack, vì Stack không bao giờ bị GC compact",
						"`new byte[1024]` rồi gọi `GC.KeepAlive` mỗi lần dùng để GC không dịch chuyển buffer đó nữa",
					],
					"answer": 0,
					"explain": "POH (Pinned Object Heap) tách các object bị pin ra khỏi vùng heap thông thường, giúp GC thoải mái compact Gen 0/1/2 mà không bị 'đinh' ghim cản đường.",
				},
			],
		},
	],
}

SPEC["topics"] = [
	"Async, Threading & Concurrency",
	"Memory, GC & Performance",
	"ASP.NET Core Pipeline & Config",
	"DI, Lifetimes & Design",
	"EF Core & Data Access",
	"Distributed: Outbox/Inbox/Saga/MQ",
	"Resilience & Observability",
	"Locking, Oversell & Idempotency",
]

from dotnet_cases import DEEPS as _EXTRA_DEEPS  # noqa: E402
from dotnet_labs import LABS as _LABS  # noqa: E402

SPEC["deeps"] = SPEC["deeps"] + _EXTRA_DEEPS
SPEC["labs"] = _LABS

import dotnet_extra as _x  # noqa: E402

SPEC["lessons"] = SPEC["lessons"] + _x.LESSONS
SPEC["shorts"] = SPEC["shorts"] + _x.SHORTS
SPEC["facts"] = SPEC["facts"] + _x.FACTS
SPEC["quizzes"] = SPEC["quizzes"] + _x.QUIZZES
SPEC["twists"] = SPEC["twists"] + _x.TWISTS
SPEC["whynots"] = SPEC["whynots"] + _x.WHYNOTS
SPEC["interviews"] = SPEC["interviews"] + _x.INTERVIEWS
SPEC["topic_drills"] = SPEC["topic_drills"] + _x.DRILLS
SPEC["deeps"] = SPEC["deeps"] + _x.DEEPS
SPEC["labs"] = SPEC["labs"] + _x.LABS
