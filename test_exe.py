"""
测试打包后的可执行文件
"""
import subprocess
import time
import os

exe_path = r'D:\study1\爬虫\dist\网络爬虫系统.exe'

print(f'测试可执行文件: {exe_path}')
print(f'文件存在: {os.path.exists(exe_path)}')

if os.path.exists(exe_path):
    print('\n启动可执行文件...')
    try:
        # 启动可执行文件
        process = subprocess.Popen(
            exe_path,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NEW_CONSOLE
        )
        
        print(f'进程已启动，PID: {process.pid}')
        print('等待3秒让窗口加载...')
        time.sleep(3)
        
        # 检查进程是否仍在运行
        if process.poll() is None:
            print('✅ 可执行文件运行正常！')
            print('GUI窗口应该已经显示')
            
            # 等待用户按回车关闭
            input('\n按回车键关闭测试程序...')
            
            # 终止进程
            process.terminate()
            process.wait(timeout=5)
            print('测试程序已关闭')
        else:
            stdout, stderr = process.communicate()
            print(f'❌ 进程已退出，返回码: {process.returncode}')
            if stderr:
                print(f'错误信息: {stderr.decode("utf-8", errors="ignore")}')
    
    except Exception as e:
        print(f'❌ 启动失败: {e}')
else:
    print('❌ 可执行文件不存在')
