#include <stdio.h>
int main(){
    int rows = 6;
    for (int i  = 0;i <= rows;i++){
        for(int k = 0;k < i;k++){
            printf("%d", i);
        }
        printf("\n");
    }
    return 0;
}